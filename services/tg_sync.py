import re
import math
import asyncio
from telethon import TelegramClient, events  # type: ignore
from telethon.errors import MessageNotModifiedError  # type: ignore
from sqlalchemy.orm import Session

from services.ai_translator import translate_words_batch
from services.file_utils import get_last_sync_id, save_last_sync_id, save_backup_json
import models
from database import SessionLocal
from config import MY_API_ID, MY_API_HASH, ENGLISH_CHANNEL_ID
import crud


WORD_PATTERN = re.compile(r"^(.*?)\s+-\s+(.*)$")

client = TelegramClient("sessions/my_acc_session", MY_API_ID, MY_API_HASH)


def process_text_to_db(text: str, message_id: int, db: Session, user_id: int):
    """
    Універсальна функція обробки тексту:
    Розумно додає тільки ТІ переклади, яких ще немає в базі,
    і ніколи не затирає існуючі (щоб уникнути вічного циклу перезапису).
    """
    added_count = 0
    updated_count = 0
    tg_actions = []

    is_ai = "[AI]" in text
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
                is_same_message = existing_word.tg_message_id == message_id

                changed = crud.merge_and_update_word(
                    db, existing_word, new_translation, example_text, is_ai, is_same_message, user_id
                )

                if changed:
                    updated_count += 1

                if not is_same_message:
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
                channel = (
                    db.query(models.Channel).filter(models.Channel.tg_channel_id == str(ENGLISH_CHANNEL_ID)).first()
                )
                channel_id = channel.id if channel else None

                new_word = crud.create_word(db, original, new_translation, message_id, channel_id)  # type: ignore

                history_record = models.ActionHistory(
                    word_id=new_word.id, old_status="none", new_status="new", user_id=user_id
                )
                db.add(history_record)
                db.commit()

                added_count += 1

    return added_count, updated_count, tg_actions


def format_ai_message(original_text: str, ai_results: dict) -> str | None:
    """Бере текст, склеює переклади, ігноруючи регістр ключів від ШІ."""
    lines = [w.strip() for w in original_text.split("\n") if w.strip()]
    formatted_words = []
    examples = []
    has_translations = False

    # Нормалізуємо ключі від ШІ до нижнього регістру (вирішує проблему "cot death")
    ai_results_lower = {k.lower().strip(): v for k, v in ai_results.items()}

    for word in lines:
        word_lower = word.lower()
        if word_lower in ai_results_lower:
            data = ai_results_lower[word_lower]
            # Беремо виправлене слово від ШІ, або оригінальне
            corrected = data.get("corrected_word", word)
            translations_str = ", ".join(data.get("translations", []))
            formatted_words.append(f"{corrected} - {translations_str}")

            if data.get("example"):
                examples.append(data.get("example"))
            has_translations = True
        else:
            # Якщо перекладу справді немає, залишаємо слово як є
            formatted_words.append(word)

    if not has_translations:
        return None

    new_text = "\n".join(formatted_words)

    if examples:
        new_text += "\nПриклад: " + " | ".join(examples)

    if "[AI]" not in new_text:
        new_text += " [AI]"

    return new_text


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
        lines = [w.strip() for w in original_input.split("\n") if w.strip()]
        print(f"🤖 Зловлено нові слова: '{lines}'. Відправляємо до ШІ...")

        ai_results = await translate_words_batch(lines)

        if ai_results and original_input in ai_results:
            new_text = format_ai_message(original_input, ai_results)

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
        channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(ENGLISH_CHANNEL_ID)).first()
        user_id = channel.user_id if channel else 1

        added, updated, tg_actions = process_text_to_db(text, event.message.id, db, user_id)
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
            channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(ENGLISH_CHANNEL_ID)).first()
            user_id = channel.user_id if channel else 1

            added, updated, tg_actions = process_text_to_db(event.message.text, event.message.id, db, user_id)
            await apply_tg_merge_actions(ENGLISH_CHANNEL_ID, tg_actions)
            if added or updated:
                print(f"✏️ [Фон] Пост відредаговано! Додано {added}, оновлено {updated}")
        finally:
            db.close()


async def run_full_channel_pipeline(target_channel_id: int, db: Session):
    """
    Майстер-пайплайн: Читає нові слова з каналу, робить бекап у JSON,
    перекладає через ШІ батчами, оновлює ТГ і записує в БД.
    """
    print(f"🚀 Запуск пайплайну для каналу: {target_channel_id}")

    if not client.is_connected():
        await client.connect()

    channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(target_channel_id)).first()
    user_id = channel.user_id if channel else 1

    last_id = get_last_sync_id()
    new_last_id = last_id

    total_added = 0
    total_updated = 0

    messages_to_process = []
    async for message in client.iter_messages(target_channel_id, min_id=last_id):
        if message.id > new_last_id:
            new_last_id = message.id

        if message.text:
            if " - " not in message.text:
                messages_to_process.append({"id": message.id, "text": message.text.strip()})
            else:
                try:
                    added, updated, tg_actions = process_text_to_db(message.text, message.id, db, user_id)  # type: ignore
                    if added or updated:
                        total_added += added
                        total_updated += updated
                        log_text = message.text.replace("\n", " ")[:30]
                        print(f"💾 Синхронізовано існуюче: {log_text}... (Додано: {added}, Оновлено: {updated})")

                    await apply_tg_merge_actions(target_channel_id, tg_actions)
                except Exception as e:
                    print(f"⚠️ Помилка з існуючим словом {message.id}: {e}")

    if not messages_to_process:
        if new_last_id > last_id:
            save_last_sync_id(new_last_id)
        print("✅ Немає нових слів для обробки. Всі слова вже перекладені.")
        return

    messages_to_process.reverse()

    print(f"📥 Знайдено {len(messages_to_process)} нових слів.")

    save_backup_json(target_channel_id, messages_to_process)

    BATCH_SIZE = 20

    total_added = 0
    total_updated = 0

    for i in range(0, len(messages_to_process), BATCH_SIZE):
        batch = messages_to_process[i : i + BATCH_SIZE]
        words_only = []
        for msg in batch:
            words_only.extend([w.strip() for w in msg["text"].split("\n") if w.strip()])

        batch_lower_bound = i // BATCH_SIZE + 1
        batch_upper_bound = math.ceil(len(messages_to_process) / BATCH_SIZE)

        print(f"🤖 Відправляємо до ШІ батч {batch_lower_bound} з {batch_upper_bound} ({len(words_only)} слів)...")

        ai_results = await translate_words_batch(words_only)

        if not ai_results:
            print("⚠️ ШІ не повернув результат для цього батчу. Йдемо далі.")
            continue

        for msg in batch:
            original_input = msg["text"]

            new_text = format_ai_message(original_input, ai_results)

            if new_text and new_text != original_input:
                try:
                    await client.edit_message(target_channel_id, msg["id"], new_text)
                    print(f"✅ Успішно оброблено: {original_input}")

                    added, updated, tg_actions = process_text_to_db(new_text, msg["id"], db, user_id)  # type: ignore

                    if added or updated:
                        total_added += added
                        total_updated += updated
                        print(f"💾 Записано в БД: {original_input} (Додано: {added}, Оновлено: {updated})")

                    await apply_tg_merge_actions(target_channel_id, tg_actions)
                except Exception as e:
                    print(f"⚠️ Помилка з повідомленням '{original_input}': {e}")

        print("⏳ Пауза 1 секунда перед наступним батчем...")
        await asyncio.sleep(1)

    save_last_sync_id(new_last_id)
    print(
        f"🎉 Пайплайн завершено! Додано в БД: {total_added}, Оновлено: {total_updated}, Останній оброблений ID: {new_last_id}"
    )
