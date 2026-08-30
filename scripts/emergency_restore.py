import sys
import os
import json

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models
from config import ENGLISH_CHANNEL_ID


def emergency_restore():
    db = SessionLocal()
    backup_file = os.path.join(parent_dir, "data", f"backup_words_{ENGLISH_CHANNEL_ID}.json")

    if not os.path.exists(backup_file):
        print(f"❌ Бекап не знайдено: {backup_file}")
        return

    try:
        with open(backup_file, "r", encoding="utf-8") as f:
            backup_data = json.load(f)

        restored_count = 0
        for b_word in backup_data:
            # Шукаємо слово в БД за його жорстким внутрішнім ID
            db_word = db.query(models.Word).filter(models.Word.id == b_word["id"]).first()

            if db_word:
                # Якщо текст відрізняється (значить його перезаписало українським) - повертаємо назад!
                if db_word.original_text != b_word["original_text"]:
                    db_word.original_text = b_word["original_text"]
                    db_word.translation = b_word["translation"]
                    db_word.example = b_word.get("example")
                    db_word.tg_message_id = b_word.get("tg_message_id")
                    db_word.channel_id = b_word.get("channel_id", ENGLISH_CHANNEL_ID)
                    db_word.is_ai = b_word.get("is_ai", False)
                    db_word.popularity = b_word.get("popularity")
                    restored_count += 1

        db.commit()
        print(f"✅ ФУХ! Успішно відновлено {restored_count} перезаписаних англійських слів з бекапу!")

        # Видаляємо всі слова українського каналу, щоб залити їх наново чисто
        from config import UKRAINIAN_CHANNEL_ID

        deleted_ua = db.query(models.Word).filter(models.Word.channel_id == UKRAINIAN_CHANNEL_ID).delete()
        db.commit()
        print(f"🧹 Видалено {deleted_ua} криво доданих українських слів (зараз заллємо їх правильно).")

    except Exception as e:
        print(f"❌ Помилка відновлення: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    emergency_restore()
