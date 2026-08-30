"""
Утиліта для авторизації в Telegram та генерації нового рядка сесії (StringSession).
Виводить згенерований ключ у консоль для подальшого збереження у конфігурації проєкту.
"""

from telethon.sync import TelegramClient
from telethon.sessions import StringSession
from config import MY_API_ID, MY_API_HASH, MY_PHONE_NUMBER

print(f"Запускаємо клієнт для номера: {MY_PHONE_NUMBER}...")

# Ініціалізуємо клієнт з порожньою StringSession
client = TelegramClient(StringSession(), MY_API_ID, MY_API_HASH)

# Явно викликаємо start, передаючи твій номер.
# Блок "with" тут не використовуємо, щоб він не перебивав наші налаштування.
client.start(phone=MY_PHONE_NUMBER)

print("\n✅ Успішно авторизовано!")
print("--- ТВІЙ РЯДОК СЕСІЇ ---")
print(client.session.save())
print("------------------------\n")

# Відключаємось коректно
client.disconnect()
