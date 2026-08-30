import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database import init_db, SessionLocal
from routers.router_handler import router_handler
from services.tg_sync import client as tg_client, run_full_channel_pipeline
from models import Channel


async def run_startup_sync():
    db = SessionLocal()
    channels = db.query(Channel).all()

    try:
        for channel in channels:
            await run_full_channel_pipeline(
                target_channel_id=int(channel.tg_channel_id), prompt_path=channel.prompt_path, db=db
            )
    except Exception as e:
        print(f"Помилка при автозавантаженні: {e}")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Ініціалізація бази даних...")
    init_db()

    print("Підключення фонового Telegram-слухача...")
    await tg_client.connect()

    print("Запуск автоматичної синхронізації історії...")
    asyncio.create_task(run_startup_sync())

    yield

    print("Вимкнення Telegram-слухача...")
    await tg_client.disconnect()


# Initializing app and toggling on router files
app = FastAPI(title="Vercera", lifespan=lifespan)
app.include_router(router_handler)
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


# Exception handler for unknown pages
@app.exception_handler(404)
async def custom_404_handler(request: Request, exc):
    return templates.TemplateResponse("404.html", {"request": request}, status_code=404)


# Starts up the server on running "main.py" file
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
