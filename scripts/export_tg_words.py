"""
Скрипт для експорту неперекладених слів з Telegram-каналу. Він шукає повідомлення без
дефіса (перекладу) та зберігає їх у JSON-файл для подальшої обробки ШІ.
"""

import json
import asyncio
import sys
import os
from telethon import TelegramClient  # type: ignore

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import MY_API_ID, MY_API_HASH, UKRAINIAN_CHANNEL_ID

client = TelegramClient("sessions/my_acc_session", MY_API_ID, MY_API_HASH)


async def export_untranslated():
    await client.start()
    untranslated_words = []

    print("Читаємо історію каналу...")
    async for msg in client.iter_messages(UKRAINIAN_CHANNEL_ID):
        if msg.text and " - " not in msg.text:
            word = msg.text.strip()
            if word and len(word) < 50:
                untranslated_words.append({"message_id": msg.id, "word": word})

    with open("data/untranslated_words.json", "w", encoding="utf-8") as f:
        json.dump(untranslated_words, f, ensure_ascii=False, indent=2)

    print(f"✅ Знайдено та збережено {len(untranslated_words)} неперекладених слів у untranslated_words.json")


if __name__ == "__main__":
    asyncio.run(export_untranslated())
