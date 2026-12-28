import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AuthSession,
    GrammarAttempt,
    GrammarExercise,
    Lexeme,
    ReviewCard,
    ReviewLog,
    User,
    UserVocabulary,
)
from app.srs import calculate_sm2


def normalize_french(text: str) -> str:
    """Normalize case and Unicode composition, but preserve French accents."""
    return unicodedata.normalize("NFC", text.strip()).casefold()


def normalize_answer(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).strip().casefold().split())


def is_answer_correct(submitted: str, accepted: list[str]) -> bool:
    normalized = normalize_answer(submitted)
    return bool(normalized) and normalized in {normalize_answer(item) for item in accepted}


async def get_or_create_telegram_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None = None,
    full_name: str | None = None,
) -> User:
    user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
    if user:
        if username:
            user.username = username
        if full_name:
            user.full_name = full_name[:160]
        await session.flush()
        return user

    user = User(
        telegram_id=telegram_id,
        username=username,
        full_name=(full_name or username or "Telegram student")[:160],
    )
    session.add(user)
    await session.flush()
    return user


async def get_or_create_dev_user(session: AsyncSession) -> User:
    user = await session.scalar(select(User).where(User.dev_identifier == "local-student"))
    if user:
        return user
    user = User(dev_identifier="local-student", full_name="Local demo student", timezone="Europe/Moscow")
    session.add(user)
    await session.flush()
    return user


async def create_auth_session(session: AsyncSession, user_id: uuid.UUID, ttl_hours: int) -> str:
    import hashlib
    import secrets
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    session.add(
        AuthSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc).replace(microsecond=0)
            + timedelta(hours=ttl_hours),
        )
    )
    await session.flush()
    return token


async def add_word(
    session: AsyncSession,
    user_id: uuid.UUID,
    lemma: str,
    translation_ru: str,
    gender: str | None = None,
    ipa: str | None = None,
    source: str = "manual",
) -> tuple[Lexeme, UserVocabulary, bool]:
    lemma = unicodedata.normalize("NFC", lemma.strip())
    translation_ru = translation_ru.strip()
    if not lemma or not translation_ru:
        raise ValueError("Both French word and Russian translation are required")
    if len(lemma) > 120 or len(translation_ru) > 300:
        raise ValueError("Word or translation is too long")

    if gender is not None and gender not in {"masculine", "feminine", "invariable"}:
        raise ValueError("gender must be masculine, feminine or invariable")

    normalized = normalize_french(lemma)
    lexeme = await session.scalar(
        select(Lexeme).where(
            Lexeme.language_code == "fr",
            Lexeme.normalized_lemma == normalized,
            Lexeme.part_of_speech == "word",
        )
    )
    if lexeme is None:
        lexeme = Lexeme(
            language_code="fr",
            lemma=lemma,
            normalized_lemma=normalized,
            part_of_speech="word",
            translation_ru=translation_ru,
            gender=gender,
            ipa=ipa,
        )
        session.add(lexeme)
        await session.flush()
    elif lexeme.translation_ru == "" and translation_ru:
        lexeme.translation_ru = translation_ru

    personal_entry = await session.scalar(
        select(UserVocabulary).where(
            UserVocabulary.user_id == user_id,
            UserVocabulary.lexeme_id == lexeme.id,
        )
    )
    if personal_entry:
        return lexeme, personal_entry, False

    personal_entry = UserVocabulary(user_id=user_id, lexeme_id=lexeme.id, source=source)
    session.add(personal_entry)
    await session.flush()
    session.add(ReviewCard(user_vocabulary_id=personal_entry.id))
    await session.flush()
    return lexeme, personal_entry, True


async def submit_review(
    session: AsyncSession,
    user_id: uuid.UUID,
    card_id: uuid.UUID,
    quality: int,
):
    card = await session.scalar(
        select(ReviewCard)
        .join(UserVocabulary, ReviewCard.user_vocabulary_id == UserVocabulary.id)
        .where(ReviewCard.id == card_id, UserVocabulary.user_id == user_id)
        .with_for_update()
    )
    if card is None:
        return None

    old_interval = card.interval_days
    old_ease = Decimal(card.ease_factor)
    result = calculate_sm2(
        quality=quality,
        repetitions=card.repetitions,
        interval_days=card.interval_days,
        ease_factor=old_ease,
        lapses=card.lapses,
    )

    card.repetitions = result.repetitions
    card.interval_days = result.interval_days
    card.ease_factor = result.ease_factor
    card.due_at = result.due_at
    card.last_reviewed_at = datetime.now(timezone.utc)
    card.lapses = result.lapses
    session.add(
        ReviewLog(
            review_card_id=card.id,
            quality=quality,
            previous_interval=old_interval,
            new_interval=result.interval_days,
            previous_ease=old_ease,
            new_ease=result.ease_factor,
        )
    )
    await session.flush()
    return result


async def record_grammar_attempt(
    session: AsyncSession,
    user_id: uuid.UUID,
    exercise: GrammarExercise,
    submitted_answer: str,
) -> tuple[bool, str]:
    correct = is_answer_correct(submitted_answer, exercise.accepted_answers)
    session.add(
        GrammarAttempt(
            user_id=user_id,
            exercise_id=exercise.id,
            submitted_answer=submitted_answer[:500],
            is_correct=correct,
        )
    )
    return correct, exercise.explanation
