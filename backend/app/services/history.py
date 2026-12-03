from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import String, func, literal, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import ConstellationRecord, DreamRecord
from app.schemas.history import HistoryPage, HistoryRecord, HistoryType


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _timestamp_string(value: datetime) -> str:
    return _as_utc(value).isoformat().replace("+00:00", "Z")


def _history_query(user_id: str, record_type: HistoryType):
    sources = []
    if record_type in ("all", "constellation"):
        sources.append(
            select(
                ConstellationRecord.id.label("id"),
                literal("constellation", type_=String()).label("type"),
                ConstellationRecord.created_at.label("created_at"),
                ConstellationRecord.result_json.label("result_json"),
            ).where(ConstellationRecord.user_id == user_id)
        )
    if record_type in ("all", "dream"):
        sources.append(
            select(
                DreamRecord.id.label("id"),
                literal("dream", type_=String()).label("type"),
                DreamRecord.created_at.label("created_at"),
                DreamRecord.result_json.label("result_json"),
            ).where(DreamRecord.user_id == user_id)
        )
    combined = union_all(*sources) if len(sources) > 1 else sources[0]
    return combined.subquery()


async def list_history(
    session: AsyncSession,
    *,
    user_id: str,
    record_type: HistoryType,
    page: int,
    page_size: int,
) -> dict:
    source = _history_query(user_id, record_type)
    total_result = await session.execute(select(func.count()).select_from(source))
    total_items = int(total_result.scalar_one())
    total_pages = math.ceil(total_items / page_size) if total_items else 0
    statement = (
        select(source)
        .order_by(source.c.created_at.desc(), source.c.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).mappings().all()
    items = [
        HistoryRecord(
            id=row["id"],
            type=row["type"],
            created_at=_timestamp_string(row["created_at"]),
            result=json.loads(row["result_json"]),
        )
        for row in rows
    ]
    return HistoryPage(
        items=items,
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        sort="createdAt:desc,id:desc",
    ).model_dump(by_alias=True)


async def get_history_record(
    session: AsyncSession,
    *,
    user_id: str,
    record_id: UUID,
) -> dict:
    record_key = str(record_id)
    constellation_result = await session.execute(
        select(ConstellationRecord).where(
            ConstellationRecord.id == record_key,
            ConstellationRecord.user_id == user_id,
        )
    )
    record = constellation_result.scalar_one_or_none()
    record_type: RecordType = "constellation"
    if record is None:
        dream_result = await session.execute(
            select(DreamRecord).where(
                DreamRecord.id == record_key,
                DreamRecord.user_id == user_id,
            )
        )
        record = dream_result.scalar_one_or_none()
        record_type = "dream"
    if record is None:
        raise AppError(404, "HISTORY_NOT_FOUND", "未找到该历史记录")

    return HistoryRecord(
        id=record.id,
        type=record_type,
        created_at=_timestamp_string(record.created_at),
        result=json.loads(record.result_json),
    ).model_dump(by_alias=True)
