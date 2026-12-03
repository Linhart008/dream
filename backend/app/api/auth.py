from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import CurrentUser, DatabaseSession, require_csrf
from app.core.config import Settings
from app.core.errors import success_response
from app.core.security import create_session_token
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserPublic
from app.services.auth import (
    SESSION_TTL_SECONDS,
    authenticate_user,
    create_login_session,
    register_user,
    revoke_login_session,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
CsrfRequired = Annotated[None, Depends(require_csrf)]


def _public_user(user: User) -> dict[str, str]:
    return UserPublic(id=user.id, username=user.username).model_dump(by_alias=True)


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key="star_dream_session",
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=settings.secure_cookie,
        samesite="lax",
        path="/",
    )


@router.get("/csrf")
async def issue_csrf_token(response: Response, request: Request) -> dict:
    token = create_session_token()
    settings: Settings = request.app.state.settings
    response.set_cookie(
        key="star_dream_csrf",
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=False,
        secure=settings.secure_cookie,
        samesite="lax",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return success_response("OK", "ok", {"csrfToken": token})


@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest,
    session: DatabaseSession,
    _csrf: CsrfRequired,
) -> dict:
    user = await register_user(
        session,
        username=body.username,
        password=body.password,
        confirm_password=body.confirm_password,
        email=body.email,
    )
    return success_response("OK", "注册成功，请登录", {"user": _public_user(user)})


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: DatabaseSession,
    _csrf: CsrfRequired,
) -> dict:
    user = await authenticate_user(session, username=body.username, password=body.password)
    token = await create_login_session(session, user.id)
    _set_session_cookie(response, token, request.app.state.settings)
    return success_response("OK", "登录成功", {"user": _public_user(user)})


@router.get("/me")
async def current_user(user: CurrentUser) -> dict:
    return success_response("OK", "ok", {"user": _public_user(user)})


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    session: DatabaseSession,
    _csrf: CsrfRequired,
) -> dict:
    await revoke_login_session(session, request.cookies.get("star_dream_session"))
    secure = request.app.state.settings.secure_cookie
    response.delete_cookie("star_dream_session", path="/", httponly=True, samesite="lax", secure=secure)
    response.delete_cookie("star_dream_csrf", path="/", samesite="lax", secure=secure)
    return success_response("OK", "已退出", None)
