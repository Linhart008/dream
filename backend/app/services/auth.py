from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import create_session_token, digest_session_token, hash_password, verify_password
from app.models import Session, User

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60


async def register_user(
    session: AsyncSession,
    *,
    username: str,
    password: str,
    confirm_password: str,
    email: str,
) -> User:
    if password != confirm_password:
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "请求参数不符合要求",
            {"fields": {"confirmPassword": "两次输入的密码不一致"}},
        )

    username_result = await session.execute(select(User.id).where(User.username == username))
    if username_result.scalar_one_or_none() is not None:
        raise AppError(409, "USERNAME_TAKEN", "用户名已存在")
    email_result = await session.execute(select(User.id).where(User.email == email))
    if email_result.scalar_one_or_none() is not None:
        raise AppError(409, "EMAIL_TAKEN", "邮箱已注册")

    user = User(
        id=str(uuid.uuid4()),
        username=username,
        email=email,
        password_hash=hash_password(password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        username_result = await session.execute(select(User.id).where(User.username == username))
        if username_result.scalar_one_or_none() is not None:
            raise AppError(409, "USERNAME_TAKEN", "用户名已存在") from None
        email_result = await session.execute(select(User.id).where(User.email == email))
        if email_result.scalar_one_or_none() is not None:
            raise AppError(409, "EMAIL_TAKEN", "邮箱已注册") from None
        raise
    return user


async def authenticate_user(session: AsyncSession, *, username: str, password: str) -> User:
    result = await session.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "AUTH_INVALID_CREDENTIALS", "用户名或密码错误")
    return user


async def create_login_session(session: AsyncSession, user_id: str) -> str:
    token = create_session_token()
    now = datetime.now(UTC)
    session.add(
        Session(
            id=str(uuid.uuid4()),
            user_id=user_id,
            token_hash=digest_session_token(token),
            created_at=now,
            expires_at=now + timedelta(seconds=SESSION_TTL_SECONDS),
        )
    )
    await session.commit()
    return token


async def revoke_login_session(session: AsyncSession, token: str | None) -> None:
    if not token:
        return
    token_hash = digest_session_token(token)
    result = await session.execute(select(Session).where(Session.token_hash == token_hash))
    login_session = result.scalar_one_or_none()
    if login_session is not None:
        await session.delete(login_session)
        await session.commit()
