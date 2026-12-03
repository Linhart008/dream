from __future__ import annotations

import secrets
from datetime import UTC, datetime
from collections.abc import AsyncIterator
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import digest_session_token
from app.models import Session, User


async def get_database_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


DatabaseSession = Annotated[AsyncSession, Depends(get_database_session)]


def _origin_tuple(value: str) -> tuple[str, str, int] | None:
    try:
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        if parsed.username or parsed.password or parsed.path not in {"", "/"}:
            return None
        if parsed.query or parsed.fragment:
            return None
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return parsed.scheme.casefold(), parsed.hostname.casefold(), port
    except ValueError:
        return None


async def require_csrf(
    request: Request,
    x_csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> None:
    origin = request.headers.get("origin")
    cookie_token = request.cookies.get("star_dream_csrf")
    expected_origin = _origin_tuple(str(request.base_url).rstrip("/"))
    supplied_origin = _origin_tuple(origin or "")
    if (
        not expected_origin
        or supplied_origin != expected_origin
        or not cookie_token
        or not x_csrf_token
        or not secrets.compare_digest(cookie_token, x_csrf_token)
    ):
        raise AppError(403, "CSRF_FAILED", "请求无法验证，请刷新页面后重试")


async def get_current_user(request: Request, session: DatabaseSession) -> User:
    token = request.cookies.get("star_dream_session")
    if not token:
        raise AppError(401, "AUTH_REQUIRED", "请先登录")

    token_hash = digest_session_token(token)
    result = await session.execute(select(Session).where(Session.token_hash == token_hash))
    login_session = result.scalar_one_or_none()
    if login_session is None:
        raise AppError(401, "AUTH_REQUIRED", "请先登录")

    expiration = login_session.expires_at
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=UTC)
    if expiration <= datetime.now(UTC):
        await session.delete(login_session)
        await session.commit()
        raise AppError(401, "AUTH_REQUIRED", "请先登录")

    user = await session.get(User, login_session.user_id)
    if user is None:
        raise AppError(401, "AUTH_REQUIRED", "请先登录")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
