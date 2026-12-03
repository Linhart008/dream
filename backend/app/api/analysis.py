from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import CurrentUser, DatabaseSession, require_csrf
from app.core.errors import success_response
from app.models import User
from app.schemas.constellation import ConstellationRequest
from app.services.constellation import analyze_constellation
from app.schemas.dream import DreamRequest
from app.services.dream import analyze_dream

router = APIRouter(prefix="/api/analysis", tags=["analysis"])
CsrfRequired = Annotated[None, Depends(require_csrf)]


@router.post("/constellation", status_code=201)
async def constellation(
    body: ConstellationRequest,
    request: Request,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfRequired,
) -> dict:
    data = await analyze_constellation(
        session,
        user_id=user.id,
        request_data=body,
        ai_service=request.app.state.ai_service,
    )
    return success_response("OK", "分析完成", data)


@router.post("/dream", status_code=201)
async def dream(
    body: DreamRequest,
    request: Request,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfRequired,
) -> dict:
    data = await analyze_dream(
        session,
        user_id=user.id,
        request_data=body,
        ai_service=request.app.state.ai_service,
    )
    return success_response("OK", "分析完成", data)
