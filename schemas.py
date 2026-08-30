from pydantic import BaseModel


class WordStatusUpdate(BaseModel):
    word_id: int
    action: str


class WordEditRequest(BaseModel):
    word_id: int
    original_text: str
    translation: str
    example: str | None = None
    is_ai: bool = False


class GenerateRequest(BaseModel):
    word: str
    channel_id: int


class ChannelCreate(BaseModel):
    tg_channel_id: str
    name: str


class ThresholdUpdate(BaseModel):
    threshold: int


class WordCreateRequest(BaseModel):
    original_text: str
    translation: str
    example: str | None = None
    is_ai: bool = False
    channel_id: int | None
