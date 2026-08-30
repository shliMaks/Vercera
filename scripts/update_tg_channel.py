"""
Скрипт для оновлення оригінальних повідомлень у Telegram-каналі.
Бере готові переклади з JSON і редагує повідомлення, додаючи переклад та приклад від ШІ.
"""

import json
import asyncio
import sys
import os
from telethon import TelegramClient  # type: ignore
from telethon.errors import FloodWaitError, MessageNotModifiedError  # type: ignore

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import MY_API_ID, MY_API_HASH, ENGLISH_CHANNEL_ID, UKRAINIAN_CHANNEL_ID

client = TelegramClient("sessions/my_acc_session", MY_API_ID, MY_API_HASH)


async def update_telegram_messages():
    input_file = "data/translated_results.json"
    progress_file = "data/tg_update_progress.json"

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"❌ Файл {input_file} не знайдено!")
        return

    if not data:
        print("Файл порожній.")
        return

    processed_ids = set()
    if os.path.exists(progress_file):
        try:
            with open(progress_file, "r", encoding="utf-8") as f:
                processed_ids = set(json.load(f))
            print(f"✅ Знайдено прогрес: {len(processed_ids)} повідомлень вже оновлено.")
        except json.JSONDecodeError:
            print("Файл прогресу пошкоджений або порожній. Починаємо спочатку.")

    remaining_data = [item for item in data if item["message_id"] not in processed_ids]

    if not remaining_data:
        print("🎉 Всі повідомлення вже успішно оновлені в Telegram!")
        return

    print(f"Залишилось оновити {len(remaining_data)} повідомлень у Telegram.")

    await client.start()
    updated_count = 0

    for index, item in enumerate(remaining_data):
        original = item["original"]
        msg_id = item["message_id"]
        translations_str = ", ".join(item["translations"])
        new_text = f"{original} - {translations_str}\nПриклад: {item['example']} [AI]"

        is_success = False

        try:
            await client.edit_message(UKRAINIAN_CHANNEL_ID, msg_id, new_text)
            updated_count += 1
            print(f"[{index + 1}/{len(remaining_data)}] ✅ Оновлено: {original}")
            is_success = True

            await asyncio.sleep(1)

        except MessageNotModifiedError:
            print(f"[{index + 1}/{len(remaining_data)}] ⏩ Пропущено (вже оновлено): {original}")
            is_success = True  # Вважаємо це успіхом, щоб більше не чіпати це повідомлення

        except FloodWaitError as e:
            print(f"\n⚠️ Telegram просить почекати! Спрацював ліміт. Спимо {e.seconds} секунд...")
            await asyncio.sleep(e.seconds)
            # is_success залишається False, скрипт спробує оновити це слово при наступному запуску

        except Exception as e:
            print(f"[{index + 1}/{len(remaining_data)}] ❌ Помилка для '{original}': {e}")
            # is_success = False, щоб можна було потім розібратися з помилкою

        # 4. Якщо повідомлення оновлено (або пропущено), записуємо його в прогрес
        if is_success:
            processed_ids.add(msg_id)
            with open(progress_file, "w", encoding="utf-8") as f:
                json.dump(list(processed_ids), f)

    print(f"\n🚀 ГОТОВО! Успішно оновлено {updated_count} повідомлень у каналі.")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(update_telegram_messages())
