from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)

    channels = relationship("Channel", back_populates="user", cascade="all, delete-orphan")
    actions = relationship("ActionHistory", back_populates="user", cascade="all, delete-orphan")


class Channel(Base):
    __tablename__ = "channels"

    id = Column(Integer, primary_key=True, index=True)
    tg_channel_id = Column(String, unique=True, index=True)
    name = Column(String)

    prompt_path = Column(String, nullable=True)

    user_id = Column(Integer, ForeignKey("users.id"))
    user = relationship("User", back_populates="channels")

    words = relationship("Word", back_populates="channel", cascade="all, delete-orphan")


class Word(Base):
    __tablename__ = "words"

    id = Column(Integer, primary_key=True, index=True)
    original_text = Column(String, index=True)
    translation = Column(String)
    tg_message_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    example = Column(String, nullable=True)
    is_ai = Column(Boolean, default=False)

    channel_id = Column(Integer, ForeignKey("channels.id"), nullable=True)
    channel = relationship("Channel", back_populates="words")

    popularity = Column(Integer, nullable=True, default=None)

    progress = relationship(
        "Progress", back_populates="word", uselist=False, cascade="all, delete-orphan", lazy="joined"
    )


class Progress(Base):
    __tablename__ = "progress"

    id = Column(Integer, primary_key=True, index=True)
    word_id = Column(Integer, ForeignKey("words.id"))
    status = Column(String, default="new")
    know_count = Column(Integer, default=0)
    last_review = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    word = relationship("Word", back_populates="progress")


class ActionHistory(Base):
    __tablename__ = "action_history"

    id = Column(Integer, primary_key=True, index=True)
    word_id = Column(Integer, ForeignKey("words.id"))
    old_status = Column(String)
    new_status = Column(String)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user_id = Column(Integer, ForeignKey("users.id"))
    user = relationship("User", back_populates="actions")
