import re
import math
import asyncio
from telethon import TelegramClient, events  # type: ignore
from telethon.errors import MessageNotModifiedError, FloodWaitError  # type: ignore
from sqlalchemy.orm import Session

from services.ai_translator import translate_words_batch
from services.file_utils import get_last_sync_id, save_last_sync_id, save_backup_json
from scripts.migrate_popularity import get_popularity_from_ai, POPULARITY_PROMPTS
import models
from database import SessionLocal
from config import MY_API_ID, MY_API_HASH
import crud

WORD_PATTERN = re.compile(r"^(.*?)\s+-\s+(.*)$")
ACTIVE_CHANNELS: set[int] = set()

client = TelegramClient("sessions/my_acc_session", MY_API_ID, MY_API_HASH)


def get_active_channel_ids():
    """Витягує список усіх tg_channel_id з бази даних при запуску"""
    db = SessionLocal()
    try:
        channels = db.query(models.Channel.tg_channel_id).all()
        # Telethon очікує числа (int), тому конвертуємо
        return [int(row[0]) for row in channels]
    except Exception as e:
        print(f"⚠️ Не вдалося завантажити канали: {e}")
        return []
    finally:
        db.close()


def process_text_to_db(text: str, message_id: int, db: Session, target_channel_id: int):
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

            existing_word = crud.get_word_by_original(db, original, target_channel_id)

            if existing_word:
                is_same_message = existing_word.tg_message_id == message_id

                changed = crud.merge_and_update_word(
                    db, existing_word, new_translation, example_text, is_ai, is_same_message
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
                    db.query(models.Channel).filter(models.Channel.tg_channel_id == str(target_channel_id)).first()
                )
                channel_id = channel.id if channel else None

                crud.create_word(db, original, new_translation, message_id, channel_id)  # type: ignore
                db.commit()

                added_count += 1

    return added_count, updated_count, tg_actions


def format_ai_message(original_text: str, ai_results: dict) -> str | None:
    """Бере текст, склеює переклади, ігноруючи регістр ключів від ШІ."""
    lines = [w.strip() for w in original_text.split("\n") if w.strip()]
    formatted_words = []
    examples = []
    has_translations = False

    # Нормалізуємо ключі від ШІ до нижнього регістру
    ai_results_lower = {k.lower().strip(): v for k, v in ai_results.items()}

    for word in lines:
        word_lower = word.lower().strip()

        data = ai_results_lower.get(word_lower)

        if not data and "(" in word_lower:
            clean_word = word_lower.split("(")[0].strip()
            data = ai_results_lower.get(clean_word)

        if data:
            # Беремо виправлене слово від ШІ або оригінальне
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


@client.on(events.NewMessage())
async def new_message_handler(event):
    if event.chat_id not in ACTIVE_CHANNELS:
        return

    text = event.message.text
    if not text:
        return

    tg_channel_id = event.chat_id
    db = SessionLocal()

    popularity_results = None
    translation_results = None
    original_input = text.strip()

    if " - " not in text:
        lines = [w.strip() for w in original_input.split("\n") if w.strip()]
        print(f"🤖 Зловлено нові слова: '{lines}'. Відправляємо до ШІ...")

        channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(tg_channel_id)).first()
        if not channel:
            db.close()
            return

        prompt_path = channel.prompt_path
        popularity_prompt_name = POPULARITY_PROMPTS.get(prompt_path, "english_popularity.txt")

        translation_results, popularity_results = await asyncio.gather(
            translate_words_batch(lines, prompt_path), get_popularity_from_ai(lines, popularity_prompt_name)
        )

        if translation_results:
            new_text = format_ai_message(original_input, translation_results)

            if new_text and new_text != original_input:
                try:
                    await client.edit_message(tg_channel_id, event.message.id, new_text)
                    print(f"✅ Повідомлення оновлено ШІ-перекладом!")
                    text = new_text
                except Exception as e:
                    print(f"⚠️ Помилка оновлення: {e}")
                    db.close()  # Не забуваємо закривати БД при виході
                    return
            else:
                print(f"❌ ШІ не повернув коректний переклад для слова '{original_input}'.")
                db.close()
                return
        else:
            print(f"❌ ШІ не повернув переклад для слова '{original_input}'. Перевір формат JSON або логіку ШІ.")
            db.close()
            return

    try:
        channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(tg_channel_id)).first()
        user_id = channel.user_id if channel else 0

        added, updated, tg_actions = process_text_to_db(text, event.message.id, db, user_id, tg_channel_id)

        if popularity_results and translation_results:
            msg_words = [w.strip() for w in original_input.split("\n") if w.strip()]
            for w in msg_words:
                w_lower = w.lower()

                # Дізнаємось, чи ШІ виправив це слово під час перекладу
                ai_trans_data = translation_results.get(w) or translation_results.get(w_lower) or {}
                corrected_w = ai_trans_data.get("corrected_word", w)

                # Шукаємо оцінку у всіх можливих варіантах ключів
                score = (
                    popularity_results.get(w)
                    or popularity_results.get(w_lower)
                    or popularity_results.get(corrected_w)
                    or popularity_results.get(corrected_w.lower())
                )

                if score is not None:
                    # Шукаємо в базі САМЕ виправлене слово
                    db_word = crud.get_word_by_original(db, corrected_w, tg_channel_id)
                    if db_word and db_word.popularity is None:
                        db_word.popularity = int(score)

            db.commit()

        if added or updated:
            print(f"✅ [Фон] Нове повідомлення записано в БД! Додано {added}, оновлено {updated}")
            await apply_tg_merge_actions(tg_channel_id, tg_actions)
    finally:
        db.close()


@client.on(events.MessageEdited())
async def edited_message_handler(event):
    if event.chat_id not in ACTIVE_CHANNELS:
        return

    if event.message.text:
        db = SessionLocal()
        tg_channel_id = event.chat_id

        try:
            channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(tg_channel_id)).first()
            user_id = channel.user_id if channel else 0

            added, updated, tg_actions = process_text_to_db(
                event.message.text, event.message.id, db, user_id, tg_channel_id
            )
            await apply_tg_merge_actions(tg_channel_id, tg_actions)
            if added or updated:
                print(f"✏️ [Фон] Пост відредаговано! Додано {added}, оновлено {updated}")
        finally:
            db.close()


@client.on(events.MessageDeleted())
async def deleted_message_handler(event):
    """
    Фоновий слухач: Якщо повідомлення видалено в Телеграмі,
    шукаємо його за tg_message_id і видаляємо з бази даних.
    """
    if event.chat_id not in ACTIVE_CHANNELS:
        return

    db = SessionLocal()
    tg_channel_id = event.chat_id

    channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(tg_channel_id)).first()
    channel_id = channel.id

    try:
        for msg_id in event.deleted_ids:
            word = (
                db.query(models.Word)
                .filter(models.Word.id == msg_id)
                .filter(models.Word.channel_id == str(channel_id))
                .first()
            )
            if word:
                crud.delete_word(db, word.id)
                print(
                    f"🗑️ [Фон] Повідомлення {msg_id} видалено в ТГ. Слово '{word.original_text}' успішно видалено з БД."
                )
    except Exception as e:
        print(f"⚠️ Помилка при синхронізації видалення: {e}")
    finally:
        db.close()


async def run_full_channel_pipeline(target_channel_id: int, prompt_path: str, db: Session):
    """
    Майстер-пайплайн: Читає нові слова з каналу, робить бекап у JSON,
    перекладає через ШІ батчами, оновлює ТГ і записує в БД.
    """
    print(f"🚀 Запуск пайплайну для каналу: {target_channel_id}")
    target_channel_id = int(target_channel_id)

    if not client.is_connected():
        await client.connect()

    channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(target_channel_id)).first()
    user_id = channel.user_id if channel else 0

    last_id = get_last_sync_id(target_channel_id)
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
                    added, updated, tg_actions = process_text_to_db(message.text, message.id, db, user_id, target_channel_id)  # type: ignore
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
            save_last_sync_id(target_channel_id, new_last_id)
        print("✅ Немає нових слів для обробки. Всі слова вже перекладені.")
        return

    messages_to_process.reverse()

    print(f"📥 Знайдено {len(messages_to_process)} нових слів.")

    save_backup_json(target_channel_id, messages_to_process)

    BATCH_SIZE = 20
    popularity_prompt_name = POPULARITY_PROMPTS.get(prompt_path, "english_popularity.txt")

    for i in range(0, len(messages_to_process), BATCH_SIZE):
        batch = messages_to_process[i : i + BATCH_SIZE]
        words_only = []
        for msg in batch:
            words_only.extend([w.strip() for w in msg["text"].split("\n") if w.strip()])

        batch_lower_bound = i // BATCH_SIZE + 1
        batch_upper_bound = math.ceil(len(messages_to_process) / BATCH_SIZE)

        print(f"🤖 Відправляємо до ШІ батч {batch_lower_bound} з {batch_upper_bound} ({len(words_only)} слів)...")

        translation_results, popularity_results = await asyncio.gather(
            translate_words_batch(words_only, prompt_path), get_popularity_from_ai(words_only, popularity_prompt_name)
        )

        if not translation_results:
            print("⚠️ ШІ не повернув результат для цього батчу. Йдемо далі.")
            continue

        for msg in batch:
            original_input = msg["text"]
            new_text = format_ai_message(original_input, translation_results)

            if new_text and new_text != original_input:
                try:
                    await client.edit_message(target_channel_id, msg["id"], new_text)

                    added, updated, tg_actions = process_text_to_db(new_text, msg["id"], db, user_id, target_channel_id)  # type: ignore

                    if popularity_results:
                        msg_words = [w.strip() for w in original_input.split("\n") if w.strip()]
                        for w in msg_words:
                            w_lower = w.lower()

                            # 1. Дізнаємось, чи ШІ виправив це слово під час перекладу
                            ai_trans_data = translation_results.get(w) or translation_results.get(w_lower) or {}
                            corrected_w = ai_trans_data.get("corrected_word", w)

                            # 2. Шукаємо оцінку у всіх можливих варіантах ключів (оригінал або виправлене)
                            score = (
                                popularity_results.get(w)
                                or popularity_results.get(w_lower)
                                or popularity_results.get(corrected_w)
                                or popularity_results.get(corrected_w.lower())
                            )

                            if score is not None:
                                # 3. Шукаємо в базі САМЕ виправлене слово (бо process_text_to_db зберіг його)
                                db_word = crud.get_word_by_original(db, corrected_w, target_channel_id)
                                if db_word and db_word.popularity is None:
                                    db_word.popularity = int(score)

                        db.commit()

                    if added or updated:
                        total_added += added
                        total_updated += updated
                        short_word = original_input.replace("\n", " ")[:25]
                        print(f"✨ Оброблено ШІ: {short_word}... (+{added}, ~{updated})")

                    await apply_tg_merge_actions(target_channel_id, tg_actions)
                except Exception as e:
                    print(f"⚠️ Помилка з повідомленням '{original_input[:20]}...': {e}")

        await asyncio.sleep(1)

    save_last_sync_id(target_channel_id, new_last_id)
    print(
        f"🎉 Пайплайн завершено! Додано в БД: {total_added}, Оновлено: {total_updated}, Останній оброблений ID: {new_last_id}"
    )


async def run_ai_upgrade_pipeline(target_channel_id: int, prompt_path: str, db: Session):
    """
    Спеціальний пайплайн: Проходиться по всіх повідомленнях каналу.
    Якщо повідомлення не має тегу [AI], відправляє його до ШІ,
    оновлює повідомлення в ТГ і записує в БД (БЕЗ перерахунку популярності).
    """
    print(f"🚀 Запуск пайплайну для каналу: {target_channel_id}")
    target_channel_id = int(target_channel_id)

    if not client.is_connected():
        await client.connect()

    channel = db.query(models.Channel).filter(models.Channel.tg_channel_id == str(target_channel_id)).first()
    user_id = channel.user_id if channel else 0

    total_updated = 0

    messages_to_process = []
    async for message in client.iter_messages(target_channel_id):
        text = message.text
        if not text:
            continue

        if "[AI]" not in message.text:
            lines = text.split("\n")
            clean_lines = []
            for line in lines:
                line_lower = line.strip().lower()
                if line_lower.startswith("приклад:") or line_lower.startswith("example:"):
                    continue
                if " - " in line:
                    clean_lines.append(line.split(" - ")[0].strip())
                elif line.strip():
                    clean_lines.append(line.strip())

            clean_text = "\n".join(clean_lines)
            if clean_text:
                messages_to_process.append({"id": message.id, "text": clean_text, "old_text": text})

    if not messages_to_process:
        print("✅ Немає нових слів для обробки. Всі слова вже перекладені.")
        return

    messages_to_process.reverse()

    print(f"📥 Знайдено {len(messages_to_process)} старих повідомлень без [AI].")

    BATCH_SIZE = 20

    for i in range(0, len(messages_to_process), BATCH_SIZE):
        batch = messages_to_process[i : i + BATCH_SIZE]
        words_only = []
        for msg in batch:
            words_only.extend([w.strip() for w in msg["text"].split("\n") if w.strip()])

        batch_lower_bound = i // BATCH_SIZE + 1
        batch_upper_bound = math.ceil(len(messages_to_process) / BATCH_SIZE)

        print(f"🤖 Відправляємо до ШІ батч {batch_lower_bound} з {batch_upper_bound} ({len(words_only)} слів)...")

        translation_results = await translate_words_batch(words_only, prompt_path)

        if not translation_results:
            print("⚠️ ШІ не повернув результат для цього батчу. Йдемо далі.")
            continue

        for msg in batch:
            original_input = msg["text"]
            new_text = format_ai_message(original_input, translation_results)

            if new_text and new_text != msg["old_text"]:
                try:
                    await client.edit_message(target_channel_id, msg["id"], new_text)

                    added, updated, tg_actions = process_text_to_db(new_text, msg["id"], db, user_id, target_channel_id)  # type: ignore
                    db.commit()

                    if added or updated:
                        total_updated += added + updated
                        short_word = original_input.replace("\n", " ")[:25]
                        print(f"✨ Оброблено ШІ: {short_word}... (+{added}, ~{updated})")

                    await apply_tg_merge_actions(target_channel_id, tg_actions)
                    await asyncio.sleep(1)

                except FloodWaitError as e:
                    print(f"🛑 Телеграм просить зачекати! Спимо {e.seconds} секунд...")
                    await asyncio.sleep(e.seconds + 2)

                    await client.edit_message(target_channel_id, msg["id"], new_text)
                    added, updated, tg_actions = process_text_to_db(
                        new_text, msg["id"], db, int(user_id), target_channel_id
                    )
                    db.commit()
                    await apply_tg_merge_actions(target_channel_id, tg_actions)
                except Exception as e:
                    print(f"⚠️ Помилка з повідомленням '{original_input[:20]}...': {e}")

        await asyncio.sleep(1)

    print(f"🎉 Пайплайн завершено! Оновлено слів: {total_updated}.")
