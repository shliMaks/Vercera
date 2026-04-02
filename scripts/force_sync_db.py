import asyncio
import sys
import os

# Додаємо корінь проєкту до шляхів, щоб працювали імпорти
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import SessionLocal
from services.tg_sync import client, process_text_to_db, apply_tg_merge_actions
from config import ENGLISH_CHANNEL_ID
import models

async def force_sync_history():
    print("🚀 Запуск примусової синхронізації перекладених слів...")
    
    # Підключаємо клієнт, якщо він ще не підключений
    if not client.is_connected():
        await client.connect()
        
    db = SessionLocal()
    try:
        # Дізнаємось ID власника каналу
        channel = db.query(models.Channel).filter(
            models.Channel.tg_channel_id == str(ENGLISH_CHANNEL_ID)
        ).first()
        user_id = channel.user_id if channel else 1

        total_added = 0
        total_updated = 0

        print(f"🔍 Скануємо історію каналу {ENGLISH_CHANNEL_ID}...")
        
        # Перебираємо ВСІ повідомлення в каналі
        async for message in client.iter_messages(ENGLISH_CHANNEL_ID):
            # Шукаємо тільки ті, що ВЖЕ мають переклад (" - ")
            if message.text and " - " in message.text:
                added, updated, tg_actions = process_text_to_db(
                    message.text, 
                    message.id, 
                    db, 
                    user_id
                )
                
                total_added += added
                total_updated += updated
                
                # Якщо знайшли дублікати під час синхронізації - мьорджимо
                if tg_actions:
                    await apply_tg_merge_actions(ENGLISH_CHANNEL_ID, tg_actions)

        print(f"🎉 Синхронізацію завершено!")
        print(f"💾 Додано 'загублених' слів у БД: {total_added}")
        print(f"🔄 Оновлено існуючих слів: {total_updated}")

    except Exception as e:
        print(f"⚠️ Помилка під час синхронізації: {e}")
    finally:
        db.close()
        await client.disconnect()

if __name__ == "__main__":
    # Щоб уникнути конфліктів Event Loop на Windows
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
    asyncio.run(force_sync_history())