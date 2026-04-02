from sqlalchemy.orm import Session
from sqlalchemy import select, delete, func
from datetime import datetime, timezone
import models


# CREATE
def create_word(
    db: Session, original_text: str, translation: str, tg_message_id: int | None = None, channel_id: int | None = None
):
    """Створює нове слово та автоматично ініціалізує його прогрес."""
    db_word = models.Word(
        original_text=original_text,
        translation=translation,
        tg_message_id=tg_message_id,
        channel_id=channel_id,  # Прив'язуємо до каналу!
    )
    db.add(db_word)
    db.flush()  # Отримуємо ID слова, але не зберігаємо остаточно

    # Одразу створюємо запис у таблиці прогресу
    db_progress = models.Progress(word_id=db_word.id, status="new")
    db.add(db_progress)

    db.commit()
    db.refresh(db_word)
    return db_word


# READ
def get_word_by_original(db: Session, text: str):
    """Шукає слово за оригінальним англійським текстом."""
    return db.query(models.Word).filter(models.Word.original_text == text).first()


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


# DELETE
def delete_word(db: Session, word_id: int):
    """Видаляє слово (завдяки cascade у моделях, прогрес видалиться сам)."""
    db_word = db.query(models.Word).filter(models.Word.id == word_id).first()
    if db_word:
        db.delete(db_word)
        db.commit()
        return True
    return False


# CHANNELS
def create_channel(db: Session, tg_channel_id: str, name: str, user_id: int):
    """Створює новий канал у базі даних."""
    db_channel = models.Channel(tg_channel_id=tg_channel_id, name=name, user_id=user_id)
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


# СТАТИСТИКА КОРИСТУВАЧА
def get_user_stats(db: Session, user_id: int = 1):
    """Динамічно рахує всю статистику користувача без ризику розсинхронізації."""
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        return None

    channels_count = db.query(models.Channel).filter(models.Channel.user_id == user_id).count()

    # Загальна кількість збережених слів
    total_words_count = db.query(models.Word).join(models.Channel).filter(models.Channel.user_id == user_id).count()

    mastered_words_count = (
        db.query(models.Word)
        .join(models.Channel)
        .join(models.Progress)
        .filter(models.Channel.user_id == user_id, models.Progress.status == "mastered")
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
        "seen_words_count": seen_words_count,
    }
