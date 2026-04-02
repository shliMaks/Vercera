import sqlite3
from config import ENGLISH_CHANNEL_ID

# ЗМІНЕНО: вказуємо правильний шлях до твоєї бази
conn = sqlite3.connect("data/vercera.db")
cursor = conn.cursor()

try:
    print("⏳ Починаємо міграцію бази даних...")

    # 1. Створюємо нову таблицю для каналів
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_channel_id VARCHAR UNIQUE,
            name VARCHAR
        )
    """
    )
    print("✅ Таблиця 'channels' створена.")

    # 2. Додаємо твій поточний канал у базу як канал №1
    cursor.execute(
        """
        INSERT OR IGNORE INTO channels (id, tg_channel_id, name)
        VALUES (1, ?, 'Мій основний канал')
    """,
        (str(ENGLISH_CHANNEL_ID),),
    )
    print("✅ Твій основний канал додано до бази.")

    # 3. Додаємо нову колонку 'channel_id' у таблицю 'words'
    # УВАГА: Якщо ти раптом запустиш скрипт двічі, ця команда видасть помилку,
    # бо колонка вже існує. Це нормально!
    cursor.execute(
        """
        ALTER TABLE words ADD COLUMN channel_id INTEGER REFERENCES channels(id)
    """
    )
    print("✅ Колонку 'channel_id' додано до слів.")

    # 4. Прив'язуємо ВІСІ старі слова до твого каналу
    cursor.execute(
        """
        UPDATE words SET channel_id = 1
    """
    )
    print("✅ Всі старі слова успішно прив'язані до твого каналу.")

    conn.commit()
    print("🎉 Міграція пройшла успішно! Жодного слова чи прогресу не втрачено.")

except Exception as e:
    print(f"⚠️ Помилка міграції (можливо, ти вже її запускав і колонка вже існує): {e}")
finally:
    conn.close()
