import asyncio
from database import SessionLocal, init_db
from services.tg_sync import sync_telegram_messages
from models import Word


async def run_test():
    # Перевіряємо чи створені таблиці
    init_db()

    # Відкриваємо сесію БД
    db = SessionLocal()

    try:
        print("=== ЕТАП 1: Запуск парсера ===")
        await sync_telegram_messages(db)

        print("\n=== ЕТАП 2: Перевірка бази даних ===")
        # Дістаємо всі слова з бази
        words = db.query(Word).all()
        print(f"Всього слів у базі: {len(words)}")

        # Виводимо останні 5 доданих слів, щоб перевірити правильність розбиття
        print("\nОстанні додані слова:")
        for w in words[-5:]:
            # Дістаємо пов'язаний статус прогресу
            status = w.progress.status if w.progress else "Немає статусу"
            print(
                f"ID: {w.id} | Англійською: '{w.original_text}' | Переклад: '{w.translation}' | Статус: {status}"
            )

    finally:
        db.close()


if __name__ == "__main__":
    # Запускаємо асинхронну функцію в синхронному файлі
    asyncio.run(run_test())
