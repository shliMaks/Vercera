from fastapi import APIRouter, Request, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import func, or_
from telethon.errors import MessageNotModifiedError  # type: ignore

from database import get_db, SessionLocal
from services.tg_sync import run_full_channel_pipeline, ACTIVE_CHANNELS
from services.ai_translator import translate_words_batch
from services.tg_sync import client as tg_client
from crud import clean_translation_string
from config import ENGLISH_CHANNEL_ID
from scripts.migrate_popularity import get_popularity_from_ai, POPULARITY_PROMPTS
import crud
import models
import schemas

api_router = APIRouter()

CURRENT_USER_ID = 1


async def run_pipeline_bg(tg_channel_id: int, prompt_path: str):
    db = SessionLocal()
    try:
        await run_full_channel_pipeline(tg_channel_id, prompt_path, db)
    except Exception as e:
        print(f"❌ Помилка фонового пайплайну для {tg_channel_id}: {e}")
    finally:
        db.close()


@api_router.post("/api/create-channel")
async def create_channel(data: schemas.ChannelCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    existing = crud.get_channel_by_tg_id(db, data.tg_channel_id)
    if existing:
        raise HTTPException(status_code=400, detail="Цей канал вже додано!")

    new_channel = crud.create_channel(db, data.tg_channel_id, data.name, CURRENT_USER_ID)
    ACTIVE_CHANNELS.add(int(data.tg_channel_id))
    prompt_file = new_channel.prompt_path
    background_tasks.add_task(run_pipeline_bg, int(data.tg_channel_id), prompt_file)

    return {"message": "Канал додано", "channel_id": new_channel.id}


@api_router.post("/api/update-status")
async def update_status(data: schemas.WordStatusUpdate, request: Request, db: Session = Depends(get_db)):
    db_progress = db.query(models.Progress).filter(models.Progress.word_id == data.word_id).first()
    if not db_progress:
        raise HTTPException(status_code=404, detail="Слово не знайдено")

    threshold_str = request.cookies.get("learning_threshold", "2")
    threshold = int(threshold_str)

    current_count = db_progress.know_count or 0

    if data.action == "know":
        new_count = current_count + 1
        if new_count >= threshold:
            new_status = "mastered"
        else:
            new_status = "learning"

    elif data.action == "dont_know":
        new_count = 0
        new_status = "new"
    else:
        raise HTTPException(status_code=400, detail="Невідома дія")

    crud.update_word_status(db, data.word_id, new_status, CURRENT_USER_ID, new_count)  # type: ignore

    query = db.query(models.Word)

    # Channel filter
    active_channel_id_str = request.cookies.get("active_channel_id")
    if active_channel_id_str:
        query = query.filter(models.Word.channel_id == int(active_channel_id_str))

    # AI filter
    ai_filter = request.cookies.get("ai_filter", "ai,manual")
    if ai_filter:
        selected_ai = [a.strip() for a in ai_filter.split(",")]

        # 🟢 Оптимізація: фільтруємо ТІЛЬКИ якщо обрано рівно один з двох варіантів
        if len(selected_ai) == 1:
            if "ai" in selected_ai:
                query = query.filter(models.Word.is_ai == True)
            elif "manual" in selected_ai:
                query = query.filter(models.Word.is_ai == False)

    # Status filter
    query = query.join(models.Progress)
    status_filter = request.cookies.get("status_filter", "new,learning")
    if status_filter:
        selected_statuses = [s.strip() for s in status_filter.split(",")]
        if selected_statuses:
            # .in_ ідеально підходить для списку статусів
            query = query.filter(models.Progress.status.in_(selected_statuses))

    # Popularity filter
    pop_filter = request.cookies.get("popularity_filter", "essential,advanced")
    if pop_filter:
        selected_pops = [p.strip() for p in pop_filter.split(",")]

        conditions = []  # Сюди будемо складати наші умови

        if "essential" in selected_pops:
            conditions.append(models.Word.popularity >= 9)
        if "advanced" in selected_pops:
            conditions.append(models.Word.popularity.between(7, 8))
        if "literary" in selected_pops:
            conditions.append(models.Word.popularity.between(5, 6))
        if "rare" in selected_pops:
            conditions.append(models.Word.popularity <= 4)

        if conditions:
            # or_(*conditions) розпаковує список і створює запит: (Умова 1 АБО Умова 2)
            # Фільтрувати .isnot(None) окремо не треба, бо None і так не пройде ці умови
            query = query.filter(or_(*conditions))

    recent_word_ids = (
        db.query(models.ActionHistory.word_id)
        .filter(models.ActionHistory.user_id == CURRENT_USER_ID)
        .order_by(models.ActionHistory.id.desc())
        .limit(100)
    )

    next_word = query.filter(models.Word.id.notin_(recent_word_ids)).order_by(func.random()).first()

    if not next_word:
        next_word = query.order_by(func.random()).first()

    user_stats = crud.get_filtered_stats(
        db,
        CURRENT_USER_ID,
        channel_id=int(active_channel_id_str) if active_channel_id_str else None,
        word_source=selected_ai,
        popularity=selected_pops,
    )

    if next_word:
        return {
            "message": "Статус оновлено",
            "next_word": {
                "id": next_word.id,
                "original_text": next_word.original_text,
                "translation": next_word.translation,
                "example": next_word.example,
                "popularity": next_word.popularity,
            },
            "stats": user_stats,
        }

    return {"message": "Статус оновлено", "next_word": None}


@api_router.post("/api/undo")
async def undo_action(db: Session = Depends(get_db)):
    restored_word_id = crud.undo_last_action(db, CURRENT_USER_ID)
    if not restored_word_id:
        raise HTTPException(status_code=404, detail="Немає дій для скасування")
    return {"message": "Дію скасовано", "word_id": restored_word_id}


@api_router.post("/api/edit-word")
async def edit_word(data: schemas.WordEditRequest, db: Session = Depends(get_db)):
    word = db.query(models.Word).filter(models.Word.id == data.word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Слово не знайдено")

    existing_word = (
        db.query(models.Word).filter(func.lower(models.Word.original_text) == data.original_text.lower()).first()
    )
    if existing_word and existing_word.id != data.word_id:
        combined = f"{existing_word.translation}, {data.translation}"
        existing_word.translation = clean_translation_string(combined)  # type: ignore

        if data.example:
            existing_word.example = data.example  # type: ignore

        if word.tg_message_id:
            try:
                if not tg_client.is_connected():
                    await tg_client.connect()
                await tg_client.delete_messages(ENGLISH_CHANNEL_ID, [word.tg_message_id])
            except Exception:
                pass

        crud.delete_word(db, word.id)  # type: ignore

        if existing_word.tg_message_id:
            new_text = f"{existing_word.original_text} - {existing_word.translation}"
            if existing_word.example:
                new_text += f"\nПриклад: {existing_word.example}"
            if existing_word.is_ai:
                new_text += " [AI]"
            try:
                await tg_client.edit_message(ENGLISH_CHANNEL_ID, existing_word.tg_message_id, new_text)
            except Exception:
                pass

        return {
            "message": "Об'єднано з існуючим",
            "word_id": existing_word.id,
            "original_text": existing_word.original_text,
            "translation": existing_word.translation,
            "example": existing_word.example,
        }

    word.original_text = data.original_text  # type: ignore
    word.translation = data.translation  # type: ignore
    if data.example is not None:
        word.example = data.example  # type: ignore
    if data.is_ai is not None:
        word.is_ai = data.is_ai  # type: ignore
    db.commit()

    if word.tg_message_id:
        new_text = f"{word.original_text} - {word.translation}"
        if word.example:
            new_text += f"\nПриклад: {word.example}"
        if word.is_ai:
            new_text += " [AI]"

        try:
            if not tg_client.is_connected():
                await tg_client.connect()
            await tg_client.edit_message(ENGLISH_CHANNEL_ID, word.tg_message_id, new_text)
        except MessageNotModifiedError:
            pass
        except Exception as e:
            print(f"⚠️ Не вдалося оновити слово: {e}")

    return {
        "message": "Успішно оновлено",
        "word_id": word.id,
        "original_text": word.original_text,
        "translation": word.translation,
        "example": word.example,
    }


@api_router.delete("/api/delete-word/{word_id}")
async def delete_word(word_id: int, db: Session = Depends(get_db)):
    word = db.query(models.Word).filter(models.Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="Слово не знайдено")

    if word.tg_message_id:
        try:
            if not tg_client.is_connected():
                await tg_client.connect()
            await tg_client.delete_messages(ENGLISH_CHANNEL_ID, [word.tg_message_id])
        except Exception as e:
            print(f"⚠️ Не вдалося видалити повідомлення: {e}")

    crud.delete_word(db, word_id)

    return {"message": "Слово успішно видалено"}


@api_router.post("/api/generate-translation")
async def generate_translation(data: schemas.GenerateRequest, request: Request, db: Session = Depends(get_db)):
    channel_id: int | None = data.channel_id
    if not channel_id:
        active_channel_id_str = request.cookies.get("active_channel_id")
        channel_id = int(active_channel_id_str) if active_channel_id_str else None

    if not channel_id:
        raise HTTPException(status_code=400, detail="Не вказано канал")

    channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()

    if not channel:
        raise HTTPException(status_code=404, detail="Канал не знайдено в базі даних")

    prompt_path = channel.prompt_path  # type: ignore

    result = await translate_words_batch([data.word], prompt_path)  # type: ignore
    if result:
        ai_data = result.get(data.word) or result.get(data.word.lower())
        if ai_data:
            translations_str = ", ".join(ai_data.get("translations", []))
            example = ai_data.get("example", "")
            return {"translation": translations_str, "example": example}

    raise HTTPException(status_code=400, detail="Не вдалося згенерувати переклад")


@api_router.post("/api/update-threshold")
async def update_threshold(data: schemas.ThresholdUpdate, db: Session = Depends(get_db)):
    # Викликаємо нашу нову функцію перерахунку
    crud.recalculate_progress_statuses(db, data.threshold)
    return {"message": f"Статуси успішно перераховано для ліміту {data.threshold}"}


@api_router.post("/api/add-word")
async def add_word(data: schemas.WordCreateRequest, request: Request, db: Session = Depends(get_db)):
    channel_id: int | None = data.channel_id
    if not channel_id:
        active_channel_id_str = request.cookies.get("active_channel_id")
        channel_id = int(active_channel_id_str) if active_channel_id_str else None

    if not channel_id:
        raise HTTPException(status_code=400, detail=f"Не вибрано канал для додавання слова!")

    # Check if word already exists
    existing_word = (
        db.query(models.Word).filter(
            func.lower(models.Word.original_text) == data.original_text.lower(), models.Word.channel_id == channel_id
        )
    ).first()

    if existing_word:
        raise HTTPException(status_code=400, detail=f"Слово '{data.original_text}' вже існує в цьому каналі!")

    channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if not channel:
        print(f"⚠️ Помилка: Канал з ID {channel_id} не знайдено в БД.")
        return

    popularity_prompt_name = POPULARITY_PROMPTS.get(str(channel.prompt_path), "english_popularity.txt")
    popularity_result = await get_popularity_from_ai([data.original_text], popularity_prompt_name)
    popularity = None

    if popularity_result:
        popularity = popularity_result.get(data.original_text) or popularity_result.get(data.original_text.lower())
        if popularity is not None:
            popularity = int(popularity)

    tg_channel_id = int(channel.tg_channel_id)

    tg_text = f"{data.original_text} - {data.translation}"
    example_text = data.example
    if data.example:
        tg_text += f"\nПриклад: {example_text}"
    if data.is_ai:
        tg_text += " [AI]"

    tg_message_id = None
    try:
        if not tg_client.is_connected():
            await tg_client.connect()

        message = await tg_client.send_message(tg_channel_id, tg_text)
        tg_message_id = message.id
    except Exception as e:
        print(f"⚠️ Не вдалося відправити слово в ТГ: {e}")

    word = crud.create_word(
        db=db,
        original_text=data.original_text,
        translation=data.translation,
        example_text=example_text,
        tg_message_id=tg_message_id,
        channel_id=channel_id,
        is_ai=data.is_ai,
        popularity=popularity,
    )

    return {
        "message": "Слово успішно додано",
        "word_id": word.id,
        "original_text": word.original_text,
        "translation": word.translation,
        "example": word.example,
    }


@api_router.get("/.well-known/appspecific/com.chrome.devtools.json", include_in_schema=False)
async def chrome_devtools_stub():
    return JSONResponse(content={})


@api_router.delete("/api/delete-channel/{channel_id}")
async def delete_channel(channel_id: int, db: Session = Depends(get_db)):
    """Повністю видаляє канал і всі його слова з бази даних"""
    channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if not channel:
        raise HTTPException(status_code=404, detail="Канал не знайдено")

    tg_id = int(channel.tg_channel_id)

    success = crud.delete_channel(db, channel_id)
    if not success:
        raise HTTPException(status_code=400, detail="Не вдалося видалити канал")

    # Зупиняємо прослуховування цього каналу Телеграм-ботом (якщо він там був)
    if tg_id in ACTIVE_CHANNELS:
        ACTIVE_CHANNELS.remove(tg_id)

    return {"message": "Канал успішно видалено"}
