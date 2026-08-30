"""
Утиліта для виведення візуальної статистики популярності слів у консоль.
Показує розподіл словника за рівнями складності та рахує кількість неоцінених слів.
"""

import sys
import os

# Додаємо кореневу папку проєкту до шляхів пошуку
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models
from sqlalchemy import func


def show_popularity_stats():
    db = SessionLocal()
    try:
        # Робимо SQL-запит: витягуємо popularity і рахуємо кількість (func.count)
        # Групуємо за popularity і сортуємо від 10 до 1
        results = (
            db.query(models.Word.popularity, func.count(models.Word.id))
            .group_by(models.Word.popularity)
            .order_by(models.Word.popularity.desc())
            .all()
        )

        print("\n📊 Статистика популярності слів (B2-C2 шкала):")
        print("-" * 45)

        total_words = 0
        unrated_count = 0

        for popularity, count in results:
            total_words += count
            if popularity is None:
                unrated_count = count
            else:
                # Малюємо візуальну шкалу (прогрес-бар) з квадратиків
                bar = "🟩" * (count // 50) + ("🟩" if count % 50 > 25 else "")
                if not bar and count > 0:
                    bar = "▫️"  # Якщо слів мало, ставимо хоча б один маленький значок

                print(f"⭐ Рівень {popularity:<2} | Слів: {count:<4} | {bar}")

        print("-" * 45)
        print(f"Всього слів у базі: {total_words}")
        if unrated_count > 0:
            print(f"⚠️ З них ще НЕ оцінено (None): {unrated_count}")
        else:
            print("✅ Всі слова успішно оцінені ШІ!")

    except Exception as e:
        print(f"❌ Помилка при зборі статистики: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    show_popularity_stats()
