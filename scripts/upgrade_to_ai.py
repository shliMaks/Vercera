import asyncio
from database import SessionLocal
from services.tg_sync import run_ai_upgrade_pipeline
import models


async def main():
    db = SessionLocal()
    try:
        channels = db.query(models.Channel).all()
        for channel in channels:
            prompt_path = channel.prompt_path
            await run_ai_upgrade_pipeline(int(channel.tg_channel_id), prompt_path, db)
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
