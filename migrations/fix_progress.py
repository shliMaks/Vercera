import sqlite3

conn = sqlite3.connect("data/vercera.db")
cursor = conn.cursor()

try:
    print("⏳ Шукаємо слова без прогресу...")

    # Робимо магію SQL: додаємо прогрес 'new' всім словам,
    # id яких немає в таблиці progress
    cursor.execute(
        """
        INSERT INTO progress (word_id, status, know_count)
        SELECT id, 'new', 0 
        FROM words 
        WHERE id NOT IN (SELECT word_id FROM progress)
    """
    )

    added_rows = cursor.rowcount
    conn.commit()

    if added_rows > 0:
        print(f"🎉 Готово! Відновлено і додано прогрес для {added_rows} 'загублених' слів.")
    else:
        print("✅ Всі слова вже мають свій прогрес!")

except Exception as e:
    print(f"⚠️ Помилка: {e}")
finally:
    conn.close()
