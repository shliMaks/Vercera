"""
Скрипт для масового виправлення поля channel_id у таблиці words.
Призначає ID=2 (укр) для слів, у яких tg_message_id знаходиться в діапазоні від 2 до 241 (крім 210).
Для решти слів (або тих, де tg_message_id відсутній) призначає ID=1 (англ).
Додатково перевіряє мову тексту (кирилиця/латиниця) для контролю.
"""

import sys
import os
import re

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models


def is_cyrillic(text: str) -> bool:
    """Перевіряє, чи є в тексті хоча б одна українська/кирилична літера."""
    return bool(re.search(r"[а-яА-ЯіІїЇєЄґҐ]", text))


def fix_all_channel_ids():
    db = SessionLocal()
    try:
        words = db.query(models.Word).all()

        updated_count = 0
        warning_count = 0

        print(f"🔍 Знайдено {len(words)} слів для перевірки...")

        for word in words:
            # 1. Твоє правило: якщо tg_message_id від 2 до 241 (крім 210) - це Укр (ID=2).
            # Не забуваємо перевірити, чи tg_message_id взагалі існує (не None).
            if word.tg_message_id and (2 <= word.tg_message_id <= 241) and (word.tg_message_id != 210):
                target_channel_id = 2  # Внутрішній ID українського каналу
                expected_language = "Укр"
            else:
                target_channel_id = 1  # Внутрішній ID англійського каналу
                expected_language = "Англ"

            # 2. Розумна перевірка мови (евристика)
            has_cyrillic = is_cyrillic(word.original_text)

            if expected_language == "Укр" and not has_cyrillic:
                print(
                    f"⚠️ Увага: Слово ID {word.id} '{word.original_text}' має бути {expected_language}, але не має кирилиці!"
                )
                warning_count += 1
            elif expected_language == "Англ" and has_cyrillic:
                print(
                    f"⚠️ Увага: Слово ID {word.id} '{word.original_text}' має бути {expected_language}, але містить кирилицю!"
                )
                warning_count += 1

            # 3. Якщо в базі зараз неправильний ID - виправляємо
            if word.channel_id != target_channel_id:
                word.channel_id = target_channel_id
                updated_count += 1

        db.commit()
        print(f"\n✅ Готово! Успішно виправлено channel_id для {updated_count} слів.")
        if warning_count > 0:
            print(f"⚠️ Було {warning_count} попереджень щодо невідповідності мов. Перевір їх у консолі вище.")

    except Exception as e:
        db.rollback()
        print(f"❌ Сталася помилка: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    fix_all_channel_ids()
