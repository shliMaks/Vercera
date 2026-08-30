import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import sessionmaker

# Налаштування шляхів для Vercera
DB_DIR = "./data"
DB_NAME = "vercera.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_DIR}/{DB_NAME}"

# Автоматичне створення папки, якщо її немає
if not os.path.exists(DB_DIR):
    os.makedirs(DB_DIR)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},  # Потрібно для SQLite в FastAPI
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db():
    """
    Ініціалізація бази даних: створює таблиці на основі моделей.
    """
    import models  # noqa

    Base.metadata.create_all(bind=engine)


def get_db():
    """
    Dependency для отримання сесії бази даних у роутах FastAPI.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
