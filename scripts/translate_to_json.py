"""
Скрипт для масового перекладу неперекладених слів за допомогою ШІ.
Читає слова з файлу, обробляє їх батчами, обходить ліміти API та зберігає результати в JSON.
"""

import json
import asyncio
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.ai_translator import translate_words_batch


async def process_translations():
    input_file = "data/untranslated_words.json"
    output_file = "data/translated_results.json"

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"❌ Файл {input_file} не знайдено!")
        return

    translated_data = []
    if os.path.exists(output_file):
        try:
            with open(output_file, "r", encoding="utf-8") as f:
                translated_data = json.load(f)
                print(f"✅ Продовжуємо з місця зупинки. Вже перекладено: {len(translated_data)} слів.")
        except json.JSONDecodeError:
            pass

    processed_ids = {item["message_id"] for item in translated_data}
    words_to_translate = [item for item in data if item["message_id"] not in processed_ids]

    if not words_to_translate:
        print("Всі слова вже перекладені!")
        return

    print(f"Залишилось перекласти: {len(words_to_translate)} слів.")

    BATCH_SIZE = 40
    i = 0  # Переходимо на while, щоб мати контроль над індексом

    while i < len(words_to_translate):
        batch = words_to_translate[i : i + BATCH_SIZE]
        words_list = [item["word"] for item in batch]

        print(f"\n⏳ Обробляємо слова з {i+1} по {i + len(batch)} (із {len(words_to_translate)})...")

        ai_results = await translate_words_batch(words_list, "ukrainian_channel.txt")

        # Якщо ШІ повернув пустоту (ліміт або помилка мережі)
        if not ai_results:
            print("⚠️ Спрацював ліміт API (429). Чекаємо 60 секунд і повторюємо цей же батч...")
            await asyncio.sleep(60)
            continue  # Повертаємось на початок циклу, `i` не збільшується!

        # Якщо все ок, розбираємо відповідь
        for item in batch:
            word = item["word"]
            if word in ai_results:
                translated_data.append(
                    {
                        "message_id": item["message_id"],
                        "original": word,
                        "translations": ai_results[word].get("translations", []),
                        "example": ai_results[word].get("example", ""),
                    }
                )

        # Записуємо прогрес
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(translated_data, f, ensure_ascii=False, indent=2)

        print(f"✅ Батч збережено.")

        # Рухаємось до наступної пачки
        i += BATCH_SIZE

        # Стандартна пауза між успішними запитами
        await asyncio.sleep(5)

    print(f"\n🚀 ГОТОВО! Всі переклади збережено у {output_file}")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(process_translations())
