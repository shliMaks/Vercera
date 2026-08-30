"""
Скрипт для створення резервної копії повідомлень з основного Telegram-каналу в бекап-канал.
Він запам'ятовує свій прогрес, щоб автоматично продовжувати копіювання після зупинок
або спрацювання антиспаму Telegram без дублювання.
"""

from telethon import TelegramClient, errors  # type: ignore
import asyncio
import os
from config import MY_API_ID, MY_API_HASH, ENGLISH_CHANNEL_ID, BACKUP_ENGLISH_CHANNEL_ID, BACKUP_ID_FILE

client = TelegramClient("sessions/my_acc_session", MY_API_ID, MY_API_HASH)

# Файл, де будемо зберігати ID останнього скопійованого повідомлення

# ! Файл  BACKUP_ID_FILE = "data/backup_last_msg_id.txt"  більше не актуальний


def get_last_id():
    if os.path.exists(BACKUP_ID_FILE):
        with open(BACKUP_ID_FILE, "r") as f:
            return int(f.read().strip())
    return 0


def save_last_id(msg_id):
    with open(BACKUP_ID_FILE, "w") as f:
        f.write(str(msg_id))


async def main():
    await client.start()
    print("Авторизація успішна. Починаємо копіювання...")

    messages = await client.get_messages(ENGLISH_CHANNEL_ID, limit=None, reverse=True)
    total_messages = len(messages)
    print(f"Знайдено {total_messages} повідомлень.")

    last_copied_id = get_last_id()
    if last_copied_id > 0:
        print(f"Відновлюємо роботу. Продовжуємо з повідомлення ID: {last_copied_id}")

    for index, msg in enumerate(messages, 1):
        # Пропускаємо те, що вже скопіювали минулого разу
        if msg.id <= last_copied_id:
            continue

        try:
            if msg.text or msg.media:
                await client.send_message(BACKUP_ENGLISH_CHANNEL_ID, msg.text, file=msg.media)
                print(f"[{index}/{total_messages}] Скопійовано повідомлення ID: {msg.id}")

                # Зберігаємо прогрес
                save_last_id(msg.id)

                # Базова затримка
                await asyncio.sleep(2)

        except errors.FloodWaitError as e:
            # Якщо Telegram каже "стоп", ми слухняно чекаємо
            print(f"\n[!] Спрацював антиспам Telegram. Чекаємо {e.seconds} секунд...")
            await asyncio.sleep(e.seconds + 5)  # Спимо скільки просять + 5 сек для надійності

            # Повторюємо спробу відправки цього ж повідомлення
            await client.send_message(BACKUP_ENGLISH_CHANNEL_ID, msg.text, file=msg.media)
            save_last_id(msg.id)
            print(f"[{index}/{total_messages}] Успішно відправлено після паузи (ID: {msg.id})")

        except Exception as e:
            print(f"Помилка при копіюванні повідомлення {msg.id}: {e}")

    print("Бекап успішно завершено!")


with client:
    client.loop.run_until_complete(main())
