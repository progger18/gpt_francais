from datetime import datetime, timezone
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_page_user, resolve_current_user
from app.config import settings
from app.database import get_db
from app.models import (
    GrammarAttempt,
    GrammarExercise,
    Lexeme,
    ReviewCard,
    User,
    UserVocabulary,
)
from app.services import add_word, record_grammar_attempt, submit_review
from app.worker.broker import generate_word_audio

router = APIRouter()
logger = logging.getLogger(__name__)


def templates_for(request: Request) -> Jinja2Templates:
    return request.app.state.templates


@router.get("/")
async def index(request: Request, session: AsyncSession = Depends(get_db)):
    try:
        user = await resolve_current_user(request, session)
        if user is None:
            raise HTTPException(status_code=401)
    except HTTPException:
        return templates_for(request).TemplateResponse(
            request=request,
            name="login.html",
            context={
                "app_name": settings.app_name,
                "dev_login_enabled": settings.development_login_enabled,
                "telegram_login_enabled": settings.telegram_oidc_enabled,
            },
        )
    return RedirectResponse("/dashboard", status_code=303)


@router.get("/dashboard")
async def dashboard(
    request: Request,
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    vocabulary_count = await session.scalar(
        select(func.count(UserVocabulary.id)).where(UserVocabulary.user_id == user.id)
    )
    due_count = await session.scalar(
        select(func.count(ReviewCard.id))
        .join(UserVocabulary, ReviewCard.user_vocabulary_id == UserVocabulary.id)
        .where(UserVocabulary.user_id == user.id, ReviewCard.due_at <= datetime.now(timezone.utc))
    )
    attempts_count = await session.scalar(
        select(func.count(GrammarAttempt.id)).where(GrammarAttempt.user_id == user.id)
    )
    return templates_for(request).TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "user": user,
            "vocabulary_count": vocabulary_count or 0,
            "due_count": due_count or 0,
            "attempts_count": attempts_count or 0,
        },
    )


@router.get("/vocabulary")
async def vocabulary(
    request: Request,
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    rows = (await session.execute(
        select(UserVocabulary, Lexeme)
        .join(Lexeme, UserVocabulary.lexeme_id == Lexeme.id)
        .where(UserVocabulary.user_id == user.id)
        .order_by(UserVocabulary.added_at.desc())
        .limit(200)
    )).all()
    return templates_for(request).TemplateResponse(
        request=request,
        name="vocabulary.html",
        context={"user": user, "rows": rows, "message": request.query_params.get("message")},
    )


@router.post("/vocabulary/add")
async def vocabulary_add(
    request: Request,
    lemma: str = Form(...),
    translation_ru: str = Form(...),
    gender: str = Form(""),
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    try:
        lexeme, _, created = await add_word(
            session,
            user.id,
            lemma,
            translation_ru,
            gender=gender or None,
            source="web",
        )
        await session.commit()
        if created:
            try:
                await generate_word_audio.kiq(str(lexeme.id))
            except Exception:
                # The word is saved even if the optional background worker is offline.
                logger.exception("Could not enqueue audio generation for lexeme %s", lexeme.id)
        message = "Добавлено" if created else "Это слово уже есть в словаре"
    except ValueError as exc:
        message = str(exc)
    return RedirectResponse(f"/vocabulary?message={message}", status_code=303)


@router.get("/review")
async def review_page(
    request: Request,
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    row = (await session.execute(
        select(ReviewCard, UserVocabulary, Lexeme)
        .join(UserVocabulary, ReviewCard.user_vocabulary_id == UserVocabulary.id)
        .join(Lexeme, UserVocabulary.lexeme_id == Lexeme.id)
        .where(UserVocabulary.user_id == user.id, ReviewCard.due_at <= datetime.now(timezone.utc))
        .order_by(ReviewCard.due_at.asc())
        .limit(1)
    )).first()
    return templates_for(request).TemplateResponse(
        request=request,
        name="review.html",
        context={"user": user, "row": row},
    )


@router.post("/review/{card_id}/answer")
async def review_answer(
    card_id: UUID,
    quality: int = Form(...),
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    if not 0 <= quality <= 5:
        raise HTTPException(status_code=422, detail="Оценка должна быть от 0 до 5")
    result = await submit_review(session, user.id, card_id, quality)
    if result is None:
        raise HTTPException(status_code=404, detail="Карточка не найдена")
    await session.commit()
    return RedirectResponse("/review", status_code=303)


@router.get("/grammar")
async def grammar_list(
    request: Request,
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    exercises = (await session.scalars(
        select(GrammarExercise).where(GrammarExercise.is_published.is_(True)).order_by(
            GrammarExercise.level, GrammarExercise.title
        )
    )).all()
    return templates_for(request).TemplateResponse(
        request=request,
        name="grammar.html",
        context={"user": user, "exercises": exercises},
    )


@router.get("/grammar/{exercise_id}")
async def grammar_exercise(
    exercise_id: UUID,
    request: Request,
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    exercise = await session.get(GrammarExercise, exercise_id)
    if exercise is None or not exercise.is_published:
        raise HTTPException(status_code=404, detail="Упражнение не найдено")
    return templates_for(request).TemplateResponse(
        request=request,
        name="exercise.html",
        context={"user": user, "exercise": exercise, "result": None},
    )


@router.post("/grammar/{exercise_id}/answer")
async def grammar_answer(
    exercise_id: UUID,
    request: Request,
    answer: str = Form(..., min_length=1, max_length=500),
    user: User = Depends(get_page_user),
    session: AsyncSession = Depends(get_db),
):
    exercise = await session.get(GrammarExercise, exercise_id)
    if exercise is None or not exercise.is_published:
        raise HTTPException(status_code=404, detail="Упражнение не найдено")
    correct, explanation = await record_grammar_attempt(session, user.id, exercise, answer)
    await session.commit()
    return templates_for(request).TemplateResponse(
        request=request,
        name="exercise.html",
        context={
            "user": user,
            "exercise": exercise,
            "result": {"correct": correct, "explanation": explanation, "answer": answer},
        },
    )
