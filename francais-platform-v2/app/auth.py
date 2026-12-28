import hashlib
import json
import secrets
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import AuthSession, User
from app.services import create_auth_session, get_or_create_dev_user, get_or_create_telegram_user

router = APIRouter(prefix="/auth", tags=["auth"])
SESSION_COOKIE = "francais_session"


def _cookie_kwargs() -> dict:
    return {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "max_age": settings.session_ttl_hours * 3600,
        "path": "/",
    }


async def resolve_current_user(request: Request, session: AsyncSession) -> User | None:
    raw_token = request.cookies.get(SESSION_COOKIE)
    if not raw_token:
        return None

    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    auth_session = await session.scalar(
        select(AuthSession)
        .where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if auth_session is None:
        return None
    return await session.get(User, auth_session.user_id)


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> User:
    user = await resolve_current_user(request, session)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


async def get_page_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> User:
    user = await resolve_current_user(request, session)
    if user is None:
        raise HTTPException(status_code=303, headers={"Location": "/"})
    return user


@router.get("/dev")
async def development_login(session: AsyncSession = Depends(get_db)):
    if not settings.development_login_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    user = await get_or_create_dev_user(session)
    token = await create_auth_session(session, user.id, settings.session_ttl_hours)
    await session.commit()
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(SESSION_COOKIE, token, **_cookie_kwargs())
    return response


@router.post("/logout")
async def logout(request: Request, session: AsyncSession = Depends(get_db)):
    raw_token = request.cookies.get(SESSION_COOKIE)
    if raw_token:
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        auth_session = await session.scalar(
            select(AuthSession).where(AuthSession.token_hash == token_hash)
        )
        if auth_session:
            auth_session.revoked_at = datetime.now(timezone.utc)
            await session.commit()
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, httponly=True, samesite="lax")
    return response


@router.get("/telegram")
async def telegram_login():
    if not settings.telegram_oidc_enabled:
        raise HTTPException(status_code=503, detail="Telegram OIDC is not configured")

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    nonce = secrets.token_urlsafe(32)
    import base64
    import hashlib as _hashlib
    challenge = base64.urlsafe_b64encode(_hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    query = urlencode(
        {
            "client_id": settings.telegram_client_id,
            "redirect_uri": settings.telegram_redirect_uri,
            "response_type": "code",
            "scope": "openid profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    response = RedirectResponse(f"https://oauth.telegram.org/auth?{query}", status_code=302)
    cookie_options = {"httponly": True, "secure": settings.cookie_secure, "samesite": "lax", "max_age": 600, "path": "/auth"}
    response.set_cookie("tg_state", state, **cookie_options)
    response.set_cookie("tg_verifier", verifier, **cookie_options)
    response.set_cookie("tg_nonce", nonce, **cookie_options)
    return response


@router.get("/telegram/callback")
async def telegram_callback(
    request: Request,
    code: str,
    state: str,
    session: AsyncSession = Depends(get_db),
):
    if not settings.telegram_oidc_enabled:
        raise HTTPException(status_code=503, detail="Telegram OIDC is not configured")

    expected_state = request.cookies.get("tg_state", "")
    verifier = request.cookies.get("tg_verifier", "")
    expected_nonce = request.cookies.get("tg_nonce", "")
    if not expected_state or not secrets.compare_digest(expected_state, state) or not verifier:
        raise HTTPException(status_code=400, detail="Invalid OIDC state")

    async with httpx.AsyncClient(timeout=20) as client:
        token_response = await client.post(
            "https://oauth.telegram.org/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.telegram_redirect_uri,
                "client_id": settings.telegram_client_id,
                "code_verifier": verifier,
            },
            auth=(settings.telegram_client_id, settings.telegram_client_secret),
        )
        token_response.raise_for_status()
        token_data = token_response.json()
        id_token = token_data.get("id_token")
        if not id_token:
            raise HTTPException(status_code=400, detail="Telegram did not return an ID token")

        unverified_header = jwt.get_unverified_header(id_token)
        kid = unverified_header.get("kid")
        jwks_response = await client.get("https://oauth.telegram.org/.well-known/jwks.json")
        jwks_response.raise_for_status()
        jwks = jwks_response.json().get("keys", [])

    jwk = next((key for key in jwks if key.get("kid") == kid), None)
    if jwk is None:
        raise HTTPException(status_code=401, detail="Unknown Telegram signing key")

    try:
        public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk))
        claims = jwt.decode(
            id_token,
            key=public_key,
            algorithms=["RS256"],
            audience=settings.telegram_client_id,
            issuer="https://oauth.telegram.org",
            options={"require": ["iss", "aud", "exp", "iat", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid Telegram ID token") from exc

    if not expected_nonce or claims.get("nonce") != expected_nonce:
        raise HTTPException(status_code=401, detail="Invalid OIDC nonce")

    telegram_id = claims.get("id") or claims.get("sub")
    try:
        telegram_id = int(telegram_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Telegram user ID is missing") from exc

    user = await get_or_create_telegram_user(
        session,
        telegram_id=telegram_id,
        username=claims.get("preferred_username"),
        full_name=claims.get("name") or claims.get("given_name") or "Telegram student",
    )
    token = await create_auth_session(session, user.id, settings.session_ttl_hours)
    await session.commit()

    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(SESSION_COOKIE, token, **_cookie_kwargs())
    for cookie_name in ("tg_state", "tg_verifier", "tg_nonce"):
        response.delete_cookie(cookie_name, path="/auth", secure=settings.cookie_secure, httponly=True, samesite="lax")
    return response
