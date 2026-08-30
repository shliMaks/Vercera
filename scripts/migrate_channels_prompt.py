"""
Скрипт міграції для додавання поля prompt_path у таблицю каналів.
Створює нову колонку в БД та призначає існуючим каналам відповідні .txt файли промптів.
"""

import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models
from sqlalchemy import text
from config import ENGLISH_CHANNEL_ID, UKRAINIAN_CHANNEL_ID


def migrate_channels():
    db = SessionLocal()
    try:
        # 1. Фізично додаємо колонку в БД
        try:
            db.execute(text("ALTER TABLE channels ADD COLUMN prompt_path VARCHAR"))
            db.commit()
            print("✅ Колонку prompt_path успішно додано до таблиці channels!")
        except Exception as e:
            db.rollback()
            print("⚠️ Колонка вже існує або сталася помилка (продовжуємо...):", e)

        # 2. Призначаємо промпти існуючим каналам
        english_channel = (
            db.query(models.Channel).filter(models.Channel.tg_channel_id == str(ENGLISH_CHANNEL_ID)).first()
        )
        if english_channel:
            english_channel.prompt_path = "english_channel.txt"
            print("✅ Англійському каналу призначено промпт: english_channel.txt")

        ukrainian_channel = (
            db.query(models.Channel).filter(models.Channel.tg_channel_id == str(UKRAINIAN_CHANNEL_ID)).first()
        )
        if ukrainian_channel:
            ukrainian_channel.prompt_path = "ukrainian_channel.txt"
            print("✅ Українському каналу призначено промпт: ukrainian_channel.txt")

        # Зберігаємо зміни
        db.commit()
        print("🎉 Міграція успішно завершена!")

    except Exception as e:
        print(f"❌ Помилка під час міграції: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    migrate_channels()
