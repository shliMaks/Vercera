from fastapi import APIRouter, Request, BackgroundTasks, Depends, HTTPException
from httpx import request
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import func
from telethon.errors import MessageNotModifiedError  # type: ignore

from database import get_db
from services.tg_sync import run_full_channel_pipeline
from services.ai_translator import translate_words_batch
from services.tg_sync import client as tg_client
from config import ENGLISH_CHANNEL_ID
import crud
import models
import schemas


api_router = APIRouter()

CURRENT_USER_ID = 1


@api_router.post("/api/channels")
async def create_channel(data: schemas.ChannelCreate, db: Session = Depends(get_db)):
    existing = crud.get_channel_by_tg_id(db, data.tg_channel_id)
    if existing:
        raise HTTPException(status_code=400, detail="Цей канал вже додано!")

    new_channel = crud.create_channel(db, data.tg_channel_id, data.name, CURRENT_USER_ID)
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

    ai_filter = request.cookies.get("ai_filter", "all")
    active_channel_id_str = request.cookies.get("active_channel_id")

    query = db.query(models.Word)

    if ai_filter == "ai":
        query = query.filter(models.Word.is_ai == True)
    elif ai_filter == "manual":
        query = query.filter(models.Word.is_ai == False)

    if active_channel_id_str:
        query = query.filter(models.Word.channel_id == int(active_channel_id_str))

    status_filter = request.cookies.get("status_filter", "to_learn")
    query = query.join(models.Progress)

    if status_filter in ["new", "learning", "mastered"]:
        query = query.filter(models.Progress.status == status_filter)
    else:
        query = query.filter(models.Progress.status.in_(["new", "learning"]))

    next_word = query.order_by(func.random()).first()

    if next_word:
        return {
            "message": "Статус оновлено",
            "next_word": {
                "id": next_word.id,
                "original_text": next_word.original_text,
                "translation": next_word.translation,
                "example": next_word.example,
            },
        }

    return {"message": "Статус оновлено", "next_word": None}


@api_router.post("/api/sync")
async def trigger_sync(background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    background_tasks.add_task(run_full_channel_pipeline, ENGLISH_CHANNEL_ID, db)
    return {"message": "Синхронізація з Telegram запущена у фоні"}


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
        raise HTTPException(status_code=400, detail=f"Слово '{data.original_text}' вже є в словнику!")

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

    db.query(models.Progress).filter(models.Progress.word_id == word_id).delete(synchronize_session=False)
    db.query(models.ActionHistory).filter(models.ActionHistory.word_id == word_id).delete(synchronize_session=False)

    db.delete(word)
    db.commit()
    return {"message": "Слово успішно видалено"}


@api_router.post("/api/generate-translation")
async def generate_translation(data: schemas.GenerateRequest):
    result = await translate_words_batch([data.word])
    if result and data.word in result:
        ai_data = result[data.word]
        translations_str = ", ".join(ai_data.get("translations", []))
        example = ai_data.get("example", "")
        return {"translation": translations_str, "example": example}

    raise HTTPException(status_code=400, detail="Не вдалося згенерувати переклад")


@api_router.post("/api/update-threshold")
async def update_threshold(data: schemas.ThresholdUpdate, db: Session = Depends(get_db)):
    # Викликаємо нашу нову функцію перерахунку
    crud.recalculate_progress_statuses(db, data.threshold)
    return {"message": f"Статуси успішно перераховано для ліміту {data.threshold}"}
