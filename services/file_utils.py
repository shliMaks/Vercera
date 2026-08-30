import json
import os
from config import SYNC_ID_FILE, BACKUP_WORDS_FILE


def get_last_sync_id(channel_id: int) -> int:
    """Читає ID останнього обробленого повідомлення для заданого каналу."""
    try:
        with open(SYNC_ID_FILE, "r", encoding="utf-8") as f:
            data: dict = json.load(f)
            return data.get(str(channel_id), 0)
    except (FileNotFoundError, ValueError):
        return 0


def save_last_sync_id(channel_id: int, msg_id: int):
    """Зберігає ID останнього обробленого повідомлення для заданого каналу."""
    # Переконуємось, що папка data/ існує
    os.makedirs(os.path.dirname(SYNC_ID_FILE), exist_ok=True)

    data: dict = {}
    try:
        with open(SYNC_ID_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # Якщо файлу ще немає або він невалідний — почнемо з порожнього словника
        pass

    data[str(channel_id)] = msg_id

    with open(SYNC_ID_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def save_backup_json(channel_id: int, word_list: list):
    """Створює резервну копію знайдених слів у JSON."""
    os.makedirs(os.path.dirname(BACKUP_WORDS_FILE), exist_ok=True)

    data = {}
    try:
        with open(BACKUP_WORDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # 🟢 ДОДАНО: Якщо файлу немає або він порожній, ігноруємо помилку
        # і просто починаємо з порожнього словника
        pass

    data[str(channel_id)] = word_list

    with open(BACKUP_WORDS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
