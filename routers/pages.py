from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import func
from database import get_db
import crud
import models

pages_router = APIRouter()
templates = Jinja2Templates(directory="templates")

CURRENT_USER_ID = 1


@pages_router.get("/")
async def welcome_page(request: Request, word_id: int | None = None, db: Session = Depends(get_db)):
    all_channels = crud.get_all_channels(db, CURRENT_USER_ID)
    user_stats = crud.get_user_stats(db, CURRENT_USER_ID)

    active_channel_id_str = request.cookies.get("active_channel_id")
    active_channel_id = int(active_channel_id_str) if active_channel_id_str else None

    if not active_channel_id and all_channels:
        active_channel_id = all_channels[0].id

    # 3. Фільтри слів (ШІ та Канал)
    ai_filter = request.cookies.get("ai_filter", "all")
    query = db.query(models.Word)

    if ai_filter == "ai":
        query = query.filter(models.Word.is_ai == True)
    elif ai_filter == "manual":
        query = query.filter(models.Word.is_ai == False)

    if active_channel_id:
        query = query.filter(models.Word.channel_id == active_channel_id)

    status_filter = request.cookies.get("status_filter", "to_learn")

    if word_id:
        word_to_learn = db.query(models.Word).filter(models.Word.id == word_id).first()
    else:
        query = query.join(models.Progress)

        if status_filter in ["new", "learning", "mastered"]:
            query = query.filter(models.Progress.status == status_filter)
        else:
            query = query.filter(models.Progress.status.in_(["new", "learning"]))

        word_to_learn = query.order_by(func.random()).first()

    return templates.TemplateResponse(
        "main-page.html",
        {
            "request": request,
            "word": word_to_learn,
            "channels": all_channels,
            "active_channel_id": active_channel_id,
            "stats": user_stats,
        },
    )
