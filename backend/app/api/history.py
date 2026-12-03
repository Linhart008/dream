from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.dependencies import CurrentUser, DatabaseSession
from app.core.errors import success_response
from app.models import User
from app.schemas.history import HistoryType
from app.services.history import get_history_record, list_history

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def history_list(
    session: DatabaseSession,
    user: CurrentUser,
    record_type: Annotated[HistoryType, Query(alias="type")] = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=20, alias="pageSize")] = 20,
) -> dict:
    data = await list_history(
        session,
        user_id=user.id,
        record_type=record_type,
        page=page,
        page_size=page_size,
    )
    return success_response("OK", "ok", data)


@router.get("/{record_id}")
async def history_detail(
    record_id: UUID,
    session: DatabaseSession,
    user: CurrentUser,
) -> dict:
    data = await get_history_record(session, user_id=user.id, record_id=record_id)
    return success_response("OK", "ok", data)
