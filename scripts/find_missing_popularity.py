"""
Скрипт для пошуку слів у базі даних, яким ще не призначено рейтинг популярності.
Він допомагає виявити записи зі значенням NULL для подальшого аналізу.
"""

import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models


def find_unrated():
    db = SessionLocal()
    try:
        unrated = db.query(models.Word).filter(models.Word.popularity == None).all()
        print("🔍 Слова, які ШІ пропустив або змінив:")
        for w in unrated:
            print(f"- {w.original_text}")
    finally:
        db.close()


if __name__ == "__main__":
    find_unrated()
