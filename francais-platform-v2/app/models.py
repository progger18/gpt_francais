from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), default="Student")
    dev_identifier: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Moscow")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    vocabulary: Mapped[list[UserVocabulary]] = relationship(back_populates="user", lazy="raise")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(lazy="raise")
    __table_args__ = (Index("ix_auth_sessions_expiry", "expires_at"),)


class Lexeme(Base):
    __tablename__ = "lexemes"
    __table_args__ = (
        UniqueConstraint(
            "language_code", "normalized_lemma", "part_of_speech", name="uq_lexeme_identity"
        ),
        CheckConstraint(
            "gender IS NULL OR gender IN ('masculine', 'feminine', 'invariable')",
            name="ck_lexeme_gender",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    language_code: Mapped[str] = mapped_column(String(8), default="fr", nullable=False)
    lemma: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_lemma: Mapped[str] = mapped_column(String(120), nullable=False)
    part_of_speech: Mapped[str] = mapped_column(String(24), default="word", nullable=False)
    translation_ru: Mapped[str] = mapped_column(String(300), nullable=False)
    gender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    ipa: Mapped[str | None] = mapped_column(String(120), nullable=True)
    audio_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user_entries: Mapped[list[UserVocabulary]] = relationship(back_populates="lexeme", lazy="raise")


class UserVocabulary(Base):
    __tablename__ = "user_vocabulary"
    __table_args__ = (
        UniqueConstraint("user_id", "lexeme_id", name="uq_user_lexeme"),
        Index("ix_user_vocabulary_user_added", "user_id", "added_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    lexeme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lexemes.id", ondelete="RESTRICT"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(24), default="manual", nullable=False)
    personal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="vocabulary", lazy="raise")
    lexeme: Mapped[Lexeme] = relationship(back_populates="user_entries", lazy="raise")
    review_card: Mapped[ReviewCard | None] = relationship(
        back_populates="user_vocabulary", uselist=False, lazy="raise", cascade="all, delete-orphan"
    )


class ReviewCard(Base):
    __tablename__ = "review_cards"
    __table_args__ = (
        CheckConstraint("repetitions >= 0", name="ck_review_repetitions"),
        CheckConstraint("interval_days >= 0", name="ck_review_interval"),
        CheckConstraint("ease_factor >= 1.30", name="ck_review_ease"),
        Index("ix_review_cards_due", "due_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_vocabulary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user_vocabulary.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    repetitions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    interval_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ease_factor: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("2.50"), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lapses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user_vocabulary: Mapped[UserVocabulary] = relationship(back_populates="review_card", lazy="raise")
    logs: Mapped[list[ReviewLog]] = relationship(back_populates="card", lazy="raise")


class ReviewLog(Base):
    __tablename__ = "review_logs"
    __table_args__ = (
        CheckConstraint("quality BETWEEN 0 AND 5", name="ck_review_quality"),
        Index("ix_review_logs_card_date", "review_card_id", "reviewed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_card_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("review_cards.id", ondelete="CASCADE"), nullable=False
    )
    quality: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    previous_interval: Mapped[int] = mapped_column(Integer, nullable=False)
    new_interval: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_ease: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    new_ease: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    card: Mapped[ReviewCard] = relationship(back_populates="logs", lazy="raise")


class GrammarExercise(Base):
    __tablename__ = "grammar_exercises"
    __table_args__ = (
        CheckConstraint("level IN ('A1', 'A2', 'B1', 'B2', 'C1')", name="ck_grammar_level"),
        CheckConstraint("difficulty BETWEEN 1 AND 5", name="ck_grammar_difficulty"),
        Index("ix_grammar_level_published", "level", "is_published"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    accepted_answers: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[int] = mapped_column(SmallInteger, default=1, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GrammarAttempt(Base):
    __tablename__ = "grammar_attempts"
    __table_args__ = (Index("ix_grammar_attempt_user_date", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("grammar_exercises.id", ondelete="CASCADE"), nullable=False
    )
    submitted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
