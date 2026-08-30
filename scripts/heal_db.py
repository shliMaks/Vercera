import sys
import os
import asyncio
import re

# Магія шляхів, щоб Python бачив базу
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import SessionLocal
import models
from services.tg_sync import client

WORD_PATTERN = re.compile(r"^(.*?)\s+-\s+(.*)$")


async def heal_database():
    print("🏥 Запуск скрипта-лікувальника бази даних...")
    db = SessionLocal()
    try:
        if not client.is_connected():
            await client.connect()

        channels = db.query(models.Channel).all()
        total_fixed = 0

        for channel in channels:
            print(f"🔄 Скануємо канал: {channel.name}...")

            async for message in client.iter_messages(int(channel.tg_channel_id)):
                if not message.text:
                    continue

                # Шукаємо слово в базі за tg_message_id (це найнадійніший зв'язок)
                db_words = (
                    db.query(models.Word)
                    .filter(models.Word.channel_id == channel.id, models.Word.tg_message_id == message.id)
                    .all()
                )

                if not db_words:
                    continue

                # Якщо старий баг випадково створив дублікати - знищуємо їх, залишаємо один оригінал
                primary_word = db_words[0]
                if len(db_words) > 1:
                    for dup in db_words[1:]:
                        db.delete(dup)
                    db.commit()

                # Парсимо актуальний текст прямо з Телеграму
                is_ai = "[AI]" in message.text
                parts = message.text.split("\nПриклад:")
                main_part = parts[0].strip()
                example_text = ""

                if len(parts) > 1:
                    example_text = parts[1].replace("[AI]", "").strip()
                elif "Example:" in message.text:
                    parts = message.text.split("\nExample:")
                    main_part = parts[0].strip()
                    example_text = parts[1].replace("[AI]", "").strip()

                lines = main_part.split("\n")
                parsed_translation = None

                for line in lines:
                    match = WORD_PATTERN.match(line)
                    if match:
                        parsed_translation = match.group(2).strip()
                        break

                changed = False

                # Лікуємо прапорець ШІ
                if is_ai and not primary_word.is_ai:
                    primary_word.is_ai = True
                    changed = True

                # Лікуємо відсутні приклади речень
                if example_text and primary_word.example != example_text:
                    primary_word.example = example_text
                    changed = True

                # Лікуємо переклад (якщо він відрізняється)
                if parsed_translation and primary_word.translation != parsed_translation:
                    primary_word.translation = parsed_translation
                    changed = True

                if changed:
                    db.commit()
                    total_fixed += 1

            print(f"✅ Канал {channel.name} вилікувано.")

        print(f"🎉 Готово! Успішно вилікувано та синхронізовано слів: {total_fixed}.")
    except Exception as e:
        print(f"❌ Помилка: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(heal_database())
