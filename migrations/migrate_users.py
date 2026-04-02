import sqlite3

conn = sqlite3.connect("data/vercera.db")
cursor = conn.cursor()

try:
    print("⏳ Створюємо таблицю користувачів...")
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR UNIQUE,
            email VARCHAR UNIQUE
        )
    """
    )

    # Створюємо дефолтного користувача
    cursor.execute(
        """
        INSERT OR IGNORE INTO users (id, username, email)
        VALUES (1, 'maksym', 'maksym@example.com')
    """
    )
    print("✅ Основного користувача (maksym) створено.")

    print("⏳ Оновлюємо таблицю channels...")
    try:
        cursor.execute("ALTER TABLE channels ADD COLUMN user_id INTEGER REFERENCES users(id)")
        cursor.execute("UPDATE channels SET user_id = 1")
        print("✅ Канали успішно прив'язані до користувача.")
    except sqlite3.OperationalError:
        print("ℹ️ Колонка user_id вже існує в channels.")

    print("⏳ Оновлюємо таблицю action_history...")
    try:
        cursor.execute("ALTER TABLE action_history ADD COLUMN user_id INTEGER REFERENCES users(id)")
        cursor.execute("UPDATE action_history SET user_id = 1")
        print("✅ Історія дій успішно прив'язана до користувача.")
    except sqlite3.OperationalError:
        print("ℹ️ Колонка user_id вже існує в action_history.")

    conn.commit()
    print("🎉 Міграція користувачів пройшла успішно!")

except Exception as e:
    print(f"⚠️ Загальна помилка міграції: {e}")
finally:
    conn.close()
