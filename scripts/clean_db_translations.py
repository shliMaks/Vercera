"""
Скрипт для масового очищення поля перекладів у базі даних від зайвих пробілів та дублікатів.
Він застосовує функцію форматування до кожного слова і зберігає оновлені дані.
"""

import asyncio
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import SessionLocal
import models
from crud import clean_translation_string


async def clean_database_translations():
    print("🧹 Запуск очищення бази даних від дублікатів у перекладах...")

    db = SessionLocal()
    try:
        words = db.query(models.Word).all()
        print(f"🔍 Знайдено {len(words)} слів для перевірки.")

        updated_count = 0

        for word in words:
            original_translation = word.translation
            cleaned_translation = clean_translation_string(original_translation)
            if not original_translation == cleaned_translation:
                word.translation = cleaned_translation
                updated_count += 1

        if updated_count > 0:
            db.commit()
            print(f"✅ Успішно очищено та оновлено слів: {updated_count}")
        else:
            print("✨ База даних вже чиста! Жодних дублікатів не знайдено.")

    except Exception as e:
        db.rollback()
        print(f"⚠️ Сталася помилка під час очищення: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(clean_database_translations())
