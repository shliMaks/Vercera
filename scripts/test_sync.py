"""
Тестовий скрипт для перевірки роботи парсера Telegram-каналу.
Він запускає повну синхронізацію та виводить останні додані слова для перевірки бази даних.
"""

import asyncio
from config import ENGLISH_CHANNEL_ID
from database import SessionLocal, init_db
from services.tg_sync import run_full_channel_pipeline
from models import Word


async def run_test():
    # Перевіряємо чи створені таблиці
    init_db()

    # Відкриваємо сесію БД
    db = SessionLocal()

    try:
        print("=== ЕТАП 1: Запуск парсера ===")
        await run_full_channel_pipeline(ENGLISH_CHANNEL_ID, db)

        print("\n=== ЕТАП 2: Перевірка бази даних ===")
        # Дістаємо всі слова з бази
        words = db.query(Word).all()
        print(f"Всього слів у базі: {len(words)}")

        # Виводимо останні 5 доданих слів, щоб перевірити правильність розбиття
        print("\nОстанні додані слова:")
        for w in words[-5:]:
            # Дістаємо пов'язаний статус прогресу
            status = w.progress.status if w.progress else "Немає статусу"
            print(f"ID: {w.id} | Англійською: '{w.original_text}' | Переклад: '{w.translation}' | Статус: {status}")

    finally:
        db.close()


if __name__ == "__main__":
    # Запускаємо асинхронну функцію в синхронному файлі
    asyncio.run(run_test())
