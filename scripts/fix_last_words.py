import sys
import os
import asyncio

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import SessionLocal
import models
import crud
from services.tg_sync import client
from services.ai_translator import translate_words_batch


async def fix_remaining_words():
    print("🛠 Запуск хірурга для останніх 17 проблемних слів...")
    db = SessionLocal()
    try:
        if not client.is_connected():
            await client.connect()

        # Знаходимо всі слова, де is_ai == False
        bad_words = db.query(models.Word).filter(models.Word.is_ai == False).all()

        if not bad_words:
            print("✅ Проблемних слів не знайдено! База чиста.")
            return

        print(f"🔍 Знайдено {len(bad_words)} слів. Починаємо лікування...")

        message_ids = set([w.tg_message_id for w in bad_words if w.tg_message_id])
        total_fixed = 0

        for msg_id in message_ids:
            all_words_in_msg = db.query(models.Word).filter(models.Word.tg_message_id == msg_id).all()

            if not all_words_in_msg:
                continue

            channel_id = all_words_in_msg[0].channel_id
            channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
            prompt_path = channel.prompt_path or "english.txt"

            words_to_keep = []

            for word in all_words_in_msg:
                if not word.is_ai:
                    print(f"🤖 Запитуємо ШІ для слова: '{word.original_text}'...")

                    ai_res = await translate_words_batch([word.original_text], prompt_path)

                    if ai_res:
                        ai_data = list(ai_res.values())[0]
                        corrected = ai_data.get("corrected_word", word.original_text)

                        # ЗАХИСТ ВІД ДУБЛІКАТІВ (IntegrityError)
                        if corrected.lower() != word.original_text.lower():
                            existing = crud.get_word_by_original(db, corrected, int(channel.tg_channel_id))
                            if existing and existing.id != word.id:
                                print(f"   🗑️ Правильне слово '{corrected}' вже є в базі. Видаляємо цю одруківку.")
                                crud.delete_word(db, word.id)
                                continue  # Викидаємо слово, йдемо до наступного

                            print(f"   💡 ШІ виправив одруківку: {word.original_text} -> {corrected}")
                            word.original_text = corrected

                        translations = ai_data.get("translations", [])
                        example = ai_data.get("example", "")

                        if translations:
                            word.translation = crud.clean_translation_string(", ".join(translations))
                        if example:
                            word.example = example

                        word.is_ai = True
                        words_to_keep.append(word)
                        total_fixed += 1
                        await asyncio.sleep(1)
                    else:
                        print(f"⚠️ ШІ не зміг перекласти '{word.original_text}'.")
                        words_to_keep.append(word)
                else:
                    words_to_keep.append(word)

            if not words_to_keep:
                continue  # Якщо всі слова з цього повідомлення виявились дублікатами і були видалені

            # Формуємо текст для ТГ (збираємо всі слова, які вижили)
            parts = []
            for w in words_to_keep:
                part = f"{w.original_text} - {w.translation}"
                if w.example:
                    part += f"\nПриклад: {w.example}"
                parts.append(part)

            new_tg_text = "\n\n".join(parts) + "\n\n[AI]"

            # ЗАХИСТ ВІД ПОВІДОМЛЕНЬ-ПРИВИДІВ
            try:
                await client.edit_message(int(channel.tg_channel_id), msg_id, text=new_tg_text)
                print(f"✅ ТГ повідомлення {msg_id} успішно оновлено!")
                db.commit()  # Зберігаємо зміни тільки якщо повідомлення справді існує
            except Exception as e:
                print(f"⚠️ Повідомлення {msg_id} немає в Телеграмі (або помилка: {e}).")
                print("🧹 Це привид! Видаляємо ці слова з бази даних...")
                for w in words_to_keep:
                    crud.delete_word(db, w.id)  # crud.delete_word робить db.commit() всередині

            await asyncio.sleep(1.5)

        print(f"🎉 Фінальна зачистка завершена! Операцій виконано: {total_fixed}")

    except Exception as e:
        print(f"❌ Критична помилка: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(fix_remaining_words())
