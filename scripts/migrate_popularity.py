import sys
import os
import asyncio
import json

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from database import SessionLocal
import models
from services.ai_translator import client, types

BATCH_SIZE = 100

# 🟢 Мапа: який промпт популярності використовувати для якого каналу
POPULARITY_PROMPTS = {
    "english_channel.txt": "english_popularity.txt",
    "ukrainian_channel.txt": "ukrainian_popularity.txt",
}


def load_prompt_template(prompt_name: str):
    path = os.path.join(parent_dir, "prompts", prompt_name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Файл промпту не знайдено: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


async def get_popularity_from_ai(words: list, prompt_name: str) -> dict:
    sorted_words = sorted(words)
    template = load_prompt_template(prompt_name)
    prompt = template.replace("{words_list}", json.dumps(sorted_words, ensure_ascii=False))

    try:
        response = await client.aio.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
                response_mime_type="application/json",
            ),
        )
        return json.loads(response.text.strip())  # type: ignore
    except Exception as e:
        print(f"⚠️ Помилка під час запиту до ШІ: {e}")
        return {}


async def assign_missing_popularity(db, channel_id: int):
    """Знаходить слова без популярності у конкретному каналі і оцінює їх."""
    channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if not channel:
        return

    # Визначаємо, який промпт використовувати (за замовчуванням англійський)
    prompt_name = POPULARITY_PROMPTS.get(channel.prompt_path, "english_popularity.txt")

    unrated_words = (
        db.query(models.Word).filter(models.Word.popularity == None, models.Word.channel_id == channel_id).all()
    )

    total_count = len(unrated_words)
    if total_count == 0:
        return

    print(f"🔍 Знайдено {total_count} слів без оцінки у каналі '{channel.name}'. Запускаємо ШІ...")

    for i in range(0, total_count, BATCH_SIZE):
        batch = unrated_words[i : i + BATCH_SIZE]
        words_texts = [w.original_text for w in batch]

        scores = await get_popularity_from_ai(words_texts, prompt_name)

        if not scores:
            print("❌ Не вдалося отримати оцінки для цього батчу.")
            continue

        updated = 0
        for db_word in batch:
            score = scores.get(db_word.original_text) or scores.get(db_word.original_text.lower())
            if score is not None:
                db_word.popularity = int(score)
                updated += 1

        db.commit()
        print(f"💾 Успішно збережено {updated} оцінок для '{channel.name}'.")
        await asyncio.sleep(2)


async def main():
    db = SessionLocal()
    try:
        # Проходимося по ВСІХ каналах у базі
        channels = db.query(models.Channel).all()
        for ch in channels:
            await assign_missing_popularity(db, ch.id)
        print("✅ Всі слова успішно оцінені!")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
