from uuid import UUID
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import GrammarExercise, Lexeme, User, UserVocabulary
from app.schemas import (
    GrammarAttemptCreate,
    GrammarAttemptRead,
    ReviewAnswer,
    ReviewResult,
    WordCreate,
    WordRead,
)
from app.services import add_word, record_grammar_attempt, submit_review
from app.worker.broker import generate_word_audio

router = APIRouter(prefix="/api/v1", tags=["api"])
logger = logging.getLogger(__name__)


@router.get("/vocabulary", response_model=list[WordRead])
async def list_vocabulary(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    rows = (await session.execute(
        select(UserVocabulary, Lexeme)
        .join(Lexeme, UserVocabulary.lexeme_id == Lexeme.id)
        .where(UserVocabulary.user_id == user.id)
        .order_by(UserVocabulary.added_at.desc())
        .limit(500)
    )).all()
    return [
        WordRead(
            entry_id=entry.id,
            lexeme_id=lexeme.id,
            lemma=lexeme.lemma,
            translation_ru=lexeme.translation_ru,
            gender=lexeme.gender,
            ipa=lexeme.ipa,
            audio_path=lexeme.audio_path,
            added_at=entry.added_at,
        )
        for entry, lexeme in rows
    ]


@router.post("/vocabulary", response_model=WordRead, status_code=201)
async def create_vocabulary_word(
    payload: WordCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    lexeme, entry, created = await add_word(
        session,
        user.id,
        payload.lemma,
        payload.translation_ru,
        gender=payload.gender,
        source="api",
    )
    await session.commit()
    if created:
        try:
            await generate_word_audio.kiq(str(lexeme.id))
        except Exception:
            logger.exception("Could not enqueue audio generation for lexeme %s", lexeme.id)
    return WordRead(
        entry_id=entry.id,
        lexeme_id=lexeme.id,
        lemma=lexeme.lemma,
        translation_ru=lexeme.translation_ru,
        gender=lexeme.gender,
        ipa=lexeme.ipa,
        audio_path=lexeme.audio_path,
        added_at=entry.added_at,
    )


@router.post("/reviews/{card_id}", response_model=ReviewResult)
async def answer_review(
    card_id: UUID,
    payload: ReviewAnswer,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    result = await submit_review(session, user.id, card_id, payload.quality)
    if result is None:
        raise HTTPException(status_code=404, detail="Card not found")
    await session.commit()
    return ReviewResult(**result.__dict__)


@router.get("/grammar")
async def list_grammar(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    exercises = (await session.scalars(
        select(GrammarExercise)
        .where(GrammarExercise.is_published.is_(True))
        .order_by(GrammarExercise.level, GrammarExercise.title)
    )).all()
    return [
        {
            "id": str(item.id),
            "slug": item.slug,
            "title": item.title,
            "level": item.level,
            "topic": item.topic,
            "prompt_text": item.prompt_text,
            "options": item.options,
            "difficulty": item.difficulty,
        }
        for item in exercises
    ]


@router.post("/grammar/{exercise_id}/attempt", response_model=GrammarAttemptRead)
async def attempt_grammar(
    exercise_id: UUID,
    payload: GrammarAttemptCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    exercise = await session.get(GrammarExercise, exercise_id)
    if exercise is None or not exercise.is_published:
        raise HTTPException(status_code=404, detail="Exercise not found")
    correct, explanation = await record_grammar_attempt(
        session, user.id, exercise, payload.answer
    )
    await session.commit()
    return GrammarAttemptRead(correct=correct, explanation=explanation)
