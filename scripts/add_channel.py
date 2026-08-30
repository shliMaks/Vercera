"""
Разовий скрипт для реєстрації нового Telegram-каналу в базі даних системи.
Він створює запис каналу, щоб його слова не змішувалися з іншими словниками, і додає його у випадаюче меню на сайті.
"""

import sys
import os

# Налаштування шляхів
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models
from config import UKRAINIAN_CHANNEL_ID


def add_new_channel():
    db = SessionLocal()
    try:
        # ВВЕДИ ДАНІ СВОГО НОВОГО КАНАЛУ ТУТ:
        channel_tg_id = str(UKRAINIAN_CHANNEL_ID)  # Заміни на реальний ID українського каналу
        channel_name = "Український словник"  # Назва, яка буде в меню на сайті

        # Перевіряємо, чи немає його вже в базі
        existing = db.query(models.Channel).filter(models.Channel.tg_channel_id == channel_tg_id).first()
        if existing:
            print(f"⚠️ Канал з ID {channel_tg_id} вже існує під назвою '{existing.name}'!")
            return

        new_channel = models.Channel(
            tg_channel_id=channel_tg_id, name=channel_name, user_id=1  # Твій дефолтний користувач
        )
        db.add(new_channel)
        db.commit()
        db.refresh(new_channel)

        print(f"✅ Успіх! Канал '{new_channel.name}' (внутрішній ID: {new_channel.id}) успішно додано в базу.")

    except Exception as e:
        print(f"❌ Помилка: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    add_new_channel()
