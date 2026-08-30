import os
import json
import asyncio
import sys
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Фікс для набридливої помилки "Event loop is closed" на Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_API_KEY)

# 🟢 РОБИМО АБСОЛЮТНИЙ ШЛЯХ ДЛЯ ПРОМПТУ
current_dir = os.path.dirname(os.path.abspath(__file__))  # Це папка services
parent_dir = os.path.dirname(current_dir)  # Це корінь (vercera)


async def translate_words_batch(words: list[str], prompt_path: str) -> dict:
    """
    Приймає список слів, відправляє їх пачкою до Gemini і повертає словник результатів.
    """
    if not words:
        return {}

    prompt_path = os.path.join(parent_dir, "prompts", prompt_path)

    with open(prompt_path, "r", encoding="utf-8") as f:
        SYSTEM_PROMPT = f.read()

    # Робимо з масиву один рядок: "1. apple\n2. ambiguous\n..."
    words_prompt = "\n".join([f"- {w}" for w in words])
    # prompt = f"Translate the following words:\n{words_prompt}"

    try:
        response = await client.aio.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=words_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )

        result = json.loads(response.text.strip())  # type: ignore
        return result

    except Exception as e:
        print(f"❌ Помилка пакетного перекладу: {e}")
        return {}


def format_ai_translation(ai_data: dict) -> str:
    """
    Перетворює JSON від ШІ у красивий рядок для нашої БД.
    Наприклад: "неоднозначний, двозначний, туманний. (Ex: The statement was ambiguous.) [AI]"
    """
    translations = ", ".join(ai_data.get("translations", []))
    example = ai_data.get("example", "")

    formatted = translations
    if example:
        formatted += f". (Ex: {example})"

    formatted += " [AI]"
    return formatted


# Блок тестування
if __name__ == "__main__":

    async def test():
        print("Відправляємо пачку слів до ШІ...")
        test_words = ["apple", "ambiguous", "to glom onto", "nag"]

        results = await translate_words_batch(test_words)

        if results:
            print("\n✅ Успішно! Ось як це виглядатиме в базі:\n")
            for word, data in results.items():
                final_string = format_ai_translation(data)
                print(f"Word: {word}")
                print(f"DB Text: {final_string}\n")

    asyncio.run(test())
