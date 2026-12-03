from __future__ import annotations

from typing import Any, Literal

from app.schemas.common import ApiSchema

HistoryType = Literal["all", "constellation", "dream"]
RecordType = Literal["constellation", "dream"]


class HistoryRecord(ApiSchema):
    id: str
    type: RecordType
    created_at: str
    result: dict[str, Any]


class HistoryPage(ApiSchema):
    items: list[HistoryRecord]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    sort: str
