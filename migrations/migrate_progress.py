import sqlite3

conn = sqlite3.connect("data/vercera.db")
cursor = conn.cursor()

try:
    print("⏳ Додаємо колонку know_count...")
    cursor.execute("ALTER TABLE progress ADD COLUMN know_count INTEGER DEFAULT 0")

    # Розумна конвертація старих даних:
    # Якщо слово було "learning" (ти клікнув 1 раз), ставимо лічильник = 1
    cursor.execute("UPDATE progress SET know_count = 1 WHERE status = 'learning'")
    # Якщо "mastered" - ставимо умовні 2
    cursor.execute("UPDATE progress SET know_count = 2 WHERE status = 'mastered'")

    conn.commit()
    print("🎉 Успіх! Лічильники додано.")
except Exception as e:
    print(f"⚠️ Помилка (можливо колонка вже є): {e}")
finally:
    conn.close()
