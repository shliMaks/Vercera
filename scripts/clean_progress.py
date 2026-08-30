import sys
import os

# 🟢 Вказуємо Python шукати модулі в кореневій папці проєкту
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models

db = SessionLocal()
# Знаходимо всі слова
words = db.query(models.Word).all()
deleted = 0

for word in words:
    # Шукаємо всі записи прогресу для одного слова
    progress_records = (
        db.query(models.Progress).filter(models.Progress.word_id == word.id).order_by(models.Progress.id.desc()).all()
    )

    # Якщо їх більше одного — залишаємо перший (найновіший), решту видаляємо
    if len(progress_records) > 1:
        for duplicate in progress_records[1:]:
            db.delete(duplicate)
            deleted += 1

db.commit()
db.close()
print(f"✅ Видалено дублікатів прогресу: {deleted}")
