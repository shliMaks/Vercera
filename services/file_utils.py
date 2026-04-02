# services/file_utils.py
import json
import os
from config import SYNC_ID_FILE

def get_last_sync_id() -> int:
    """Читає ID останнього обробленого повідомлення."""
    try:
        with open(SYNC_ID_FILE, "r") as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0

def save_last_sync_id(msg_id: int):
    """Зберігає ID останнього обробленого повідомлення."""
    # Переконуємось, що папка data/ існує
    os.makedirs(os.path.dirname(SYNC_ID_FILE), exist_ok=True)
    with open(SYNC_ID_FILE, "w") as f:
        f.write(str(msg_id))

def save_backup_json(target_channel_id: int, data: list):
    """Створює резервну копію знайдених слів у JSON."""
    backup_filename = f"data/backup_words_{target_channel_id}.json" # Зберігаємо в data/
    with open(backup_filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"💾 Бекап збережено у файл: {backup_filename}")