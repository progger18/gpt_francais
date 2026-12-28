from datetime import datetime
from decimal import Decimal
from uuid import UUID
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WordCreate(BaseModel):
    lemma: str = Field(min_length=1, max_length=120)
    translation_ru: str = Field(min_length=1, max_length=300)
    gender: Literal["masculine", "feminine", "invariable"] | None = None

    @field_validator("lemma", "translation_ru", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class WordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    entry_id: UUID
    lexeme_id: UUID
    lemma: str
    translation_ru: str
    gender: str | None
    ipa: str | None
    audio_path: str | None
    added_at: datetime


class ReviewAnswer(BaseModel):
    quality: int = Field(ge=0, le=5)


class ReviewResult(BaseModel):
    repetitions: int
    interval_days: int
    ease_factor: Decimal
    due_at: datetime
    lapses: int


class GrammarAttemptCreate(BaseModel):
    answer: str = Field(min_length=1, max_length=500)


class GrammarAttemptRead(BaseModel):
    correct: bool
    explanation: str
