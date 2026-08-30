from sqlalchemy import or_
from sqlalchemy.orm import Session
from sqlalchemy import select, delete, func
from datetime import datetime, timezone
import models


# CREATE
def create_word(
    db: Session,
    original_text: str,
    translation: str,
    tg_message_id: int | None,
    channel_id: int,
    example_text: str | None = "",
    is_ai: bool = False,
    popularity: int | None = None,
):
    """Створює нове слово та автоматично ініціалізує його прогрес."""
    translation = clean_translation_string(translation)
    db_word = models.Word(
        original_text=original_text,
        translation=translation,
        example=example_text,
        is_ai=is_ai,
        tg_message_id=tg_message_id,
        channel_id=channel_id,
        popularity=popularity,
    )
    db.add(db_word)
    db.flush()

    existing_progress = db.query(models.Progress).filter(models.Progress.word_id == db_word.id).first()

    if not existing_progress:
        db_progress = models.Progress(word_id=db_word.id, status="new")
        db.add(db_progress)

    db.commit()
    db.refresh(db_word)
    return db_word


# GET
def get_word_by_original(db: Session, text: str, tg_channel_id: int):
    """Шукає слово за оригінальним текстом у конкретному каналі (за його Telegram ID)."""
    return (
        db.query(models.Word)
        .join(models.Channel, models.Word.channel_id == models.Channel.id)
        .filter(func.lower(models.Word.original_text) == text.lower())
        .filter(models.Channel.tg_channel_id == str(tg_channel_id))
        .first()
    )


def get_words_to_learn(db: Session, limit: int = 10, channel_id: int | None = None):
    """Повертає список слів, які мають статус 'new' або 'learning' для КОНКРЕТНОГО каналу."""
    query = db.query(models.Word).join(models.Progress).filter(models.Progress.status.in_(["new", "learning"]))

    if channel_id:
        query = query.filter(models.Word.channel_id == channel_id)

    return query.limit(limit).all()


def get_all_words(db: Session, skip: int = 0, limit: int = 100, channel_id: int | None = None):
    """Повертає всі слова з пагінацією."""
    query = db.query(models.Word)
    if channel_id:
        query = query.filter(models.Word.channel_id == channel_id)
    return query.offset(skip).limit(limit).all()


# UPDATE
def update_word_status(db: Session, word_id: int, new_status: str, user_id: int, know_count: int):
    """Оновлює статус навчання для слова та зберігає дію в історію конкретного юзера."""
    db_progress = db.query(models.Progress).filter(models.Progress.word_id == word_id).first()
    if db_progress:
        history_record = models.ActionHistory(
            word_id=word_id,
            old_status=db_progress.status,
            new_status=new_status,
            user_id=user_id,
        )
        db.add(history_record)

        clean_old_action_history(db, user_id)

        db_progress.status = new_status  # type: ignore
        db_progress.know_count = know_count  # type: ignore
        db_progress.last_review = datetime.now(timezone.utc)  # type: ignore

        db.commit()
        db.refresh(db_progress)
    return db_progress


def undo_last_action(db: Session, user_id: int):
    """Бере останню дію зі стеку, скасовує її і повертає ID слова."""
    # Шукаємо найостанніший запис
    last_action = (
        db.query(models.ActionHistory)
        .filter(models.ActionHistory.user_id == user_id)
        .order_by(models.ActionHistory.id.desc())
        .first()
    )

    if not last_action:
        return None

    db_progress = db.query(models.Progress).filter(models.Progress.word_id == last_action.word_id).first()
    if db_progress:
        db_progress.status = last_action.old_status  # type: ignore

    word_id = last_action.word_id

    db.delete(last_action)
    db.commit()

    return word_id


def merge_and_update_word(
    db: Session,
    existing_word: models.Word,
    new_translation: str,
    example_text: str,
    is_ai: bool,
    is_same_message: bool,
) -> bool:
    """Розумно зливає переклади та записує дію в історію. Повертає True, якщо були зміни."""
    changed = False
    existing_parts = [p.strip().lower() for p in existing_word.translation.split(",")]
    new_parts = [p.strip() for p in new_translation.split(",")]

    added_new_parts = []
    for part in new_parts:
        if part.lower() not in existing_parts:
            added_new_parts.append(part)
            existing_parts.append(part.lower())

    if added_new_parts:
        existing_word.translation += ", " + ", ".join(added_new_parts)  # type: ignore
        changed = True

    if is_same_message:
        if example_text and existing_word.example != example_text:
            existing_word.example = example_text  # type: ignore
            changed = True
    else:
        if example_text and not existing_word.example:
            existing_word.example = example_text  # type: ignore
            changed = True

    if is_ai and not existing_word.is_ai:
        existing_word.is_ai = True  # type: ignore
        changed = True

    if changed:
        existing_word.translation = clean_translation_string(existing_word.translation)  # type: ignore
        db.commit()

    return changed


def clean_translation_string(translation_str: str) -> str:
    """
    Приймає рядок перекладів (наприклад: "видатний, достойний, видатний"),
    очищає від зайвих пробілів, порожніх елементів та дублікатів (без урахування регістру),
    зберігаючи оригінальний порядок слів.
    """
    if not translation_str:
        return ""

    # 1. Розбиваємо рядок за комою і прибираємо зайві пробіли навколо слів
    parts = [p.strip() for p in translation_str.split(",") if p.strip()]

    # 2. Фільтруємо дублікати, ігноруючи регістр символів
    seen = set()
    unique_parts = []
    for part in parts:
        part_lower = part.lower()
        if part_lower not in seen:
            seen.add(part_lower)
            unique_parts.append(part)  # Зберігаємо оригінальний регістр першого входження

    # 3. Зклеюємо назад через кому
    return ", ".join(unique_parts)


# DELETE
def delete_word(db: Session, word_id: int):
    """Видаляє слово разом з його прогресом та історією дій."""
    db_word = db.query(models.Word).filter(models.Word.id == word_id).first()
    if not db_word:
        return False

    db.query(models.Progress).filter(models.Progress.word_id == word_id).delete(synchronize_session=False)
    db.query(models.ActionHistory).filter(models.ActionHistory.word_id == word_id).delete(synchronize_session=False)

    db.delete(db_word)
    db.commit()

    return True


def delete_channel(db: Session, channel_id: int):
    """Повністю видаляє канал і всі його слова з бази даних"""
    channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if not channel:
        return False

    db.delete(channel)
    db.commit()

    return True


# CHANNELS
def create_channel(
    db: Session, tg_channel_id: str, name: str, user_id: int, prompt_path: str = "ukrainian_channel.txt"
):
    """Створює новий канал у базі даних."""
    db_channel = models.Channel(
        tg_channel_id=tg_channel_id,
        name=name,
        user_id=user_id,
        prompt_path=prompt_path,
    )
    db.add(db_channel)
    db.commit()
    db.refresh(db_channel)
    return db_channel


def get_channel_by_tg_id(db: Session, tg_channel_id: str):
    return db.query(models.Channel).filter(models.Channel.tg_channel_id == tg_channel_id).first()


def get_all_channels(db: Session, user_id: int):
    """Повертає канали тільки вибраного користувача."""
    return db.query(models.Channel).filter(models.Channel.user_id == user_id).all()


# PROGRESS & HISTORY
def recalculate_progress_statuses(db: Session, new_threshold: int):
    """Масово перераховує статуси всіх слів у базі при зміні ліміту вивчення."""

    db.query(models.Progress).filter(
        models.Progress.status == "mastered", models.Progress.know_count < new_threshold
    ).update({"status": "learning"}, synchronize_session=False)

    db.query(models.Progress).filter(
        models.Progress.status == "learning", models.Progress.know_count >= new_threshold
    ).update({"status": "mastered"}, synchronize_session=False)

    db.commit()


def clean_old_action_history(db: Session, user_id: int):
    """Видаляє всі записи з ActionHistory, залишаючи лише 100 найновіших."""
    stmt = (
        select(models.ActionHistory.id)
        .filter(models.ActionHistory.user_id == user_id)
        .order_by(models.ActionHistory.id.desc())
        .offset(100)
        .limit(1)
    )
    # ВИПРАВЛЕНО: використовуємо db замість session
    boundary_id = db.scalar(stmt)

    if boundary_id is not None:
        delete_stmt = delete(models.ActionHistory).where(
            models.ActionHistory.user_id == user_id, models.ActionHistory.id <= boundary_id
        )
        # ВИПРАВЛЕНО: використовуємо db замість session
        db.execute(delete_stmt)


# USER STATS
def get_user_stats(db: Session, user_id: int):
    """Динамічно рахує всю статистику користувача."""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        return None

    channels_count = db.query(models.Channel).filter(models.Channel.user_id == user_id).count()

    total_words_count = db.query(models.Word).join(models.Channel).filter(models.Channel.user_id == user_id).count()

    mastered_words_count = (
        db.query(models.Word)
        .join(models.Channel)
        .join(models.Progress)
        .filter(models.Channel.user_id == user_id, models.Progress.status == "mastered")
        .count()
    )

    learning_words_count = (
        db.query(models.Word)
        .join(models.Channel)
        .join(models.Progress)
        .filter(models.Channel.user_id == user_id, models.Progress.status == "learning")
        .count()
    )

    new_words_count = (
        db.query(models.Word)
        .join(models.Channel)
        .join(models.Progress)
        .filter(models.Channel.user_id == user_id, models.Progress.status == "new")
        .count()
    )

    seen_words_count = (
        db.query(func.max(models.ActionHistory.id)).filter(models.ActionHistory.user_id == user_id).scalar() or 0
    )

    return {
        "username": user.username,
        "channels_count": channels_count,
        "total_words_count": total_words_count,
        "mastered_words_count": mastered_words_count,
        "learning_words_count": learning_words_count,
        "new_words_count": new_words_count,
        "seen_words_count": seen_words_count,
    }


def get_filtered_stats(
    db: Session,
    user_id: int,
    channel_id: int | None = None,
    word_source: list | None = None,
    popularity: list | None = None,
):
    """Динамічно рахує статистику користувача враховуючи обрані зараз фільтри."""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        return None
    base_query = (
        db.query(models.Word).join(models.Progress).join(models.Channel).filter(models.Channel.user_id == user_id)
    )

    # 1. Фільтр за каналом
    if channel_id:
        base_query = base_query.filter(models.Word.channel_id == channel_id)

    # 2. Фільтр за джерелом (AI / Manual)
    if word_source and len(word_source) == 1:
        if "ai" in word_source:
            base_query = base_query.filter(models.Word.is_ai == True)
        elif "manual" in word_source:
            base_query = base_query.filter(models.Word.is_ai == False)

    # 3. Фільтр за популярністю
    if popularity:
        pop_conditions = []
        if "essential" in popularity:
            pop_conditions.append(models.Word.popularity >= 9)
        if "advanced" in popularity:
            pop_conditions.append(models.Word.popularity.between(7, 8))
        if "literary" in popularity:
            pop_conditions.append(models.Word.popularity.between(5, 6))
        if "rare" in popularity:
            pop_conditions.append(models.Word.popularity <= 4)

        if pop_conditions:
            base_query = base_query.filter(or_(*pop_conditions))

    total_words_count = base_query.count()
    new_words_count = base_query.filter(models.Progress.status == "new").count()
    learning_words_count = base_query.filter(models.Progress.status == "learning").count()
    mastered_words_count = base_query.filter(models.Progress.status == "mastered").count()

    return {
        "total_words_count": total_words_count,
        "mastered_words_count": mastered_words_count,
        "learning_words_count": learning_words_count,
        "new_words_count": new_words_count,
        "username": user.username,
    }
