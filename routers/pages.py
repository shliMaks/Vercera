from fastapi import APIRouter, Request, Depends, Query
from fastapi.templating import Jinja2Templates
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy.sql.expression import func, or_
from database import get_db
import crud
import models

pages_router = APIRouter()
templates = Jinja2Templates(directory="templates")

CURRENT_USER_ID = 1


@pages_router.get("/")
async def welcome_page(
    request: Request,
    word: int | None = Query(None),
    db: Session = Depends(get_db),
):
    all_channels = crud.get_all_channels(db, CURRENT_USER_ID)

    active_channel_id_str = request.cookies.get("active_channel_id")
    active_channel_id = int(active_channel_id_str) if active_channel_id_str else None

    if not active_channel_id and all_channels:
        active_channel_id = all_channels[0].id

    # 1. Збираємо фільтри з куків (з новими дефолтами для множинного вибору)
    ai_filter = request.cookies.get("ai_filter", "ai,manual")
    selected_ai = [a.strip() for a in ai_filter.split(",")] if ai_filter else []

    status_filter = request.cookies.get("status_filter", "new,learning")
    selected_statuses = [s.strip() for s in status_filter.split(",")] if status_filter else []

    pop_filter = request.cookies.get("popularity_filter", "essential,advanced")
    selected_pops = [p.strip() for p in pop_filter.split(",")] if pop_filter else []

    user_stats = crud.get_filtered_stats(
        db,
        CURRENT_USER_ID,
        channel_id=int(active_channel_id_str) if active_channel_id_str else None,
        word_source=selected_ai,
        popularity=selected_pops,
    )

    word_to_learn = None

    # Якщо в URL передано конкретне слово (?word=ID) — намагаємося знайти його
    if word:
        word_query = db.query(models.Word).filter(models.Word.id == word)
        if active_channel_id:
            word_query = word_query.filter(models.Word.channel_id == active_channel_id)
        word_to_learn = word_query.first()

    # Якщо конкретного слова немає — шукаємо за загальними фільтрами
    if not word_to_learn:
        query = db.query(models.Word)

        # Фільтр за каналом
        if active_channel_id:
            query = query.filter(models.Word.channel_id == active_channel_id)

        # Фільтр за джерелом (AI / Manual) — оптимізовано
        if len(selected_ai) == 1:
            if "ai" in selected_ai:
                query = query.filter(models.Word.is_ai == True)
            elif "manual" in selected_ai:
                query = query.filter(models.Word.is_ai == False)

        # Фільтр за статусом (через .join та .in_)
        query = query.join(models.Progress)
        if selected_statuses:
            query = query.filter(models.Progress.status.in_(selected_statuses))

        # Фільтр за популярністю (через or_ та міждіапазони)
        if selected_pops:
            pop_conditions = []
            if "essential" in selected_pops:
                pop_conditions.append(models.Word.popularity >= 9)
            if "advanced" in selected_pops:
                pop_conditions.append(models.Word.popularity.between(7, 8))
            if "literary" in selected_pops:
                pop_conditions.append(models.Word.popularity.between(5, 6))
            if "rare" in selected_pops:
                pop_conditions.append(models.Word.popularity <= 4)

            if pop_conditions:
                query = query.filter(or_(*pop_conditions))

        recent_word_ids = (
            db.query(models.ActionHistory.word_id)
            .filter(models.ActionHistory.user_id == CURRENT_USER_ID)
            .order_by(models.ActionHistory.id.desc())
            .limit(100)
        )

        word_to_learn = query.filter(models.Word.id.notin_(recent_word_ids)).order_by(func.random()).first()

        if not word_to_learn:
            word_to_learn = query.order_by(func.random()).first()

    response = templates.TemplateResponse(
        "main-page.html",
        {
            "request": request,
            "word": word_to_learn,
            "channels": all_channels,
            "active_channel_id": active_channel_id,
            "stats": user_stats,
        },
    )

    if not active_channel_id_str and active_channel_id:
        response.set_cookie("active_channel_id", str(active_channel_id), max_age=30 * 24 * 60 * 60)

    return response


# Заглушка для браузерів, які автоматично шукають favicon.ico в корені
@pages_router.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse("static/favicon.svg")
