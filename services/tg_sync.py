import re
import json
import math
import asyncio
from telethon import TelegramClient, events  # type: ignore
from telethon.errors import MessageNotModifiedError  # type: ignore
from sqlalchemy.orm import Session

from services.ai_translator import translate_words_batch
import models
from database import SessionLocal
from config import MY_API_ID, MY_API_HASH, ENGLISH_CHANNEL_ID
import crud


WORD_PATTERN = re.compile(r"^(.*?)\s+-\s+(.*)$")

client = TelegramClient("sessions/my_acc_session2", MY_API_ID, MY_API_HASH)


def process_text_to_db(text: str, message_id: int, db: Session):
    """
    Універсальна функція обробки тексту:
    Розумно додає тільки ТІ переклади, яких ще немає в базі,
    і ніколи не затирає існуючі (щоб уникнути вічного циклу перезапису).
    """
    added_count = 0
    updated_count = 0
    tg_actions = []

    is_ai_flag = "[AI]" in text
    example_text = ""
    parts = text.split("\nПриклад:")
    main_part = parts[0].strip()

    if len(parts) > 1:
        example_text = parts[1].replace("[AI]", "").strip()

    lines = main_part.split("\n")
    for line in lines:
        match = WORD_PATTERN.match(line)
        if match:
            original = match.group(1).strip()
            new_translation = match.group(2).strip()

            if not new_translation:
                continue

            existing_word = crud.get_word_by_original(db, original)

            if existing_word:
                changed = False
                existing_parts = [p.strip().lower() for p in existing_word.translation.split(",")]
                new_parts = [p.strip() for p in new_translation.split(",")]

                added_new_parts = []
                for part in new_parts:
                    if part.lower() not in existing_parts:
                        added_new_parts.append(part)
                        existing_parts.append(part.lower())

                if added_new_parts:
                    existing_word.translation += ", " + ", ".join(added_new_parts)
                    changed = True

                is_duplicate_msg = existing_word.tg_message_id != message_id

                # Захист від перезапису прикладів + мьордж
                if not is_duplicate_msg:
                    if example_text and existing_word.example != example_text:
                        existing_word.example = example_text
                        changed = True
                else:
                    if example_text and not existing_word.example:
                        existing_word.example = example_text
                        changed = True

                if is_ai_flag and not existing_word.is_ai:
                    existing_word.is_ai = True
                    changed = True

                if changed:
                    db.commit()
                    updated_count += 1

                if is_duplicate_msg:
                    merged_text = f"{existing_word.original_text} - {existing_word.translation}"
                    if existing_word.example:
                        merged_text += f"\nПриклад: {existing_word.example}"
                    if existing_word.is_ai:
                        merged_text += " [AI]"

                    tg_actions.append(
                        {
                            "delete_id": message_id,
                            "edit_id": existing_word.tg_message_id,
                            "new_text": merged_text,
                        }
                    )
            else:
                new_word = models.Word(
                    original_text=original,
                    translation=new_translation,
                    tg_message_id=message_id,
                    example=example_text,
                    is_ai=is_ai_flag,
                )
                db.add(new_word)
                db.commit()
                added_count += 1

    return added_count, updated_count, tg_actions


def format_ai_word_text(original_input: str, ai_data: dict) -> str:
    """Форматує JSON від ШІ у готовий текст для Телеграму."""
    corrected_word = ai_data.get("corrected_word", original_input)
    translations_str = ", ".join(ai_data.get("translations", []))
    example = ai_data.get("example", "")
    return f"{corrected_word} - {translations_str}\nПриклад: {example} [AI]"


async def apply_tg_merge_actions(channel_id: int, tg_actions: list):
    """Виконує команди видалення/оновлення в Телеграмі для злиття дублікатів."""
    if not tg_actions:
        return

    for action in tg_actions:
        try:
            await client.delete_messages(channel_id, [action["delete_id"]])
            await client.edit_message(channel_id, action["edit_id"], action["new_text"])
            print(f"🧹 Мьордж: видалено дублікат {action['delete_id']}, оновлено оригінал {action['edit_id']}.")
            await asyncio.sleep(1)
        except MessageNotModifiedError:
            print(f"🧹 Мьордж: видалено дублікат {action['delete_id']} (оригінал {action['edit_id']} вже актуальний).")
            await asyncio.sleep(1)
        except Exception as e:
            print(f"⚠️ Оригінал {action['edit_id']} недоступний. Дублікат видалено. Помилка: {e}")


@client.on(events.NewMessage(chats=ENGLISH_CHANNEL_ID))
async def new_message_handler(event):
    text = event.message.text
    if not text:
        return

    if " - " not in text:
        original_input = text.strip()
        print(f"🤖 Зловлено нове слово: '{original_input}'. Відправляємо до ШІ...")

        ai_results = await translate_words_batch([original_input])

        if ai_results and original_input in ai_results:
            new_text = format_ai_word_text(original_input, ai_results[original_input])

            try:
                await client.edit_message(ENGLISH_CHANNEL_ID, event.message.id, new_text)
                print(f"✅ Повідомлення оновлено ШІ-перекладом!")
            except Exception as e:
                print(f"⚠️ Помилка оновлення: {e}")
            return
        else:
            print(f"❌ ШІ не повернув переклад для слова '{original_input}'. Перевір формат JSON або логіку ШІ.")
            return

    db = SessionLocal()
    try:
        added, updated, tg_actions = process_text_to_db(text, event.message.id, db)
        if added or updated:
            print(f"✅ [Фон] Нове повідомлення записано в БД! Додано {added}, оновлено {updated}")

            await apply_tg_merge_actions(ENGLISH_CHANNEL_ID, tg_actions)
    finally:
        db.close()


@client.on(events.MessageEdited(chats=ENGLISH_CHANNEL_ID))
async def edited_message_handler(event):
    if event.message.text:
        db = SessionLocal()
        try:
            added, updated, tg_actions = process_text_to_db(event.message.text, event.message.id, db)
            await apply_tg_merge_actions(ENGLISH_CHANNEL_ID, tg_actions)
            if added or updated:
                print(f"✏️ [Фон] Пост відредаговано! Додано {added}, оновлено {updated}")
        finally:
            db.close()


async def sync_telegram_messages(db: Session):
    if not client.is_connected():
        await client.connect()

    total_added = 0
    total_updated = 0

    try:
        async for message in client.iter_messages(ENGLISH_CHANNEL_ID, limit=None):
            if message.text:
                added, updated, tg_actions = process_text_to_db(message.text, message.id, db)
                total_added += added
                total_updated += updated

                await apply_tg_merge_actions(ENGLISH_CHANNEL_ID, tg_actions)

            await asyncio.sleep(0.001)

        print(f"🔄 Синхронізація історії: додано {total_added}, оновлено {total_updated}")
    except Exception as e:
        print(f"Помилка парсингу історії: {e}")


async def run_full_channel_pipeline(target_channel_id: int, db: Session):
    """
    Майстер-пайплайн: Читає нові слова з каналу, робить бекап у JSON,
    перекладає через ШІ батчами, оновлює ТГ і записує в БД.
    """
    print(f"🚀 Запуск пайплайну для каналу: {target_channel_id}")

    if not client.is_connected():
        await client.connect()

    messages_to_process = []
    async for message in client.iter_messages(target_channel_id, limit=None):
        if message.text and " - " not in message.text:
            messages_to_process.append({"id": message.id, "text": message.text.strip()})

    if not messages_to_process:
        print("✅ Немає нових слів для обробки. Всі слова вже перекладені.")
        return

    print(f"📥 Знайдено {len(messages_to_process)} нових слів.")

    backup_filename = f"backup_words_{target_channel_id}.json"
    with open(backup_filename, "w", encoding="utf-8") as f:
        json.dump(messages_to_process, f, ensure_ascii=False, indent=2)
    print(f"💾 Бекап збережено у файл: {backup_filename}")

    BATCH_SIZE = 20

    total_added = 0
    total_updated = 0

    for i in range(0, len(messages_to_process), BATCH_SIZE):
        batch = messages_to_process[i : i + BATCH_SIZE]
        words_only = [msg["text"] for msg in batch]
        batch_lower_bound = i // BATCH_SIZE + 1
        batch_upper_bound = math.ceil(len(messages_to_process) / BATCH_SIZE)

        print(f"🤖 Відправляємо до ШІ батч {batch_lower_bound} з {batch_upper_bound}...")

        ai_results = await translate_words_batch(words_only)

        if not ai_results:
            print("⚠️ ШІ не повернув результат для цього батчу. Йдемо далі.")
            continue

        for msg in batch:
            original_input = msg["text"]

            if original_input in ai_results:
                new_text = format_ai_word_text(original_input, ai_results[original_input])

                try:
                    await client.edit_message(target_channel_id, msg["id"], new_text)

                    added, updated, tg_actions = process_text_to_db(new_text, msg["id"], db)
                    total_added += added
                    total_updated += updated

                    # 4. Мьорджимо дублікати
                    await apply_tg_merge_actions(target_channel_id, tg_actions)

                    print(f"✅ Успішно оброблено: {original_input}")
                except Exception as e:
                    print(f"⚠️ Помилка з повідомленням '{original_input}': {e}")

        print("⏳ Пауза 1 секунда перед наступним батчем...")
        await asyncio.sleep(1)

    print(f"🎉 Пайплайн завершено! Додано в БД: {total_added}, Оновлено: {total_updated}")
