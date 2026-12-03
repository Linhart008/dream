from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import DreamRecord
from app.schemas.dream import DreamRequest

DISCLAIMER = "仅供娱乐，不构成诊断或确定性预测。"
ANALYSIS_DEADLINE_SECONDS = 10


async def analyze_dream(
    session: AsyncSession,
    *,
    user_id: str,
    request_data: DreamRequest,
    ai_service,
) -> dict:
    deadline = asyncio.get_running_loop().time() + ANALYSIS_DEADLINE_SECONDS
    try:
        async with asyncio.timeout_at(deadline):
            model_result = await ai_service.generate_dream(request_data)
            result = {
                **model_result.model_dump(by_alias=True),
                "disclaimer": DISCLAIMER,
            }
            created_at = datetime.now(UTC)
            record = DreamRecord(
                id=str(uuid.uuid4()),
                user_id=user_id,
                created_at=created_at,
                result_json=json.dumps(result, ensure_ascii=False, separators=(",", ":")),
            )
            session.add(record)
            await session.commit()
    except TimeoutError as error:
        await session.rollback()
        raise AppError(504, "AI_TIMEOUT", "分析超时，请稍后重试") from error

    return {
        "id": record.id,
        "type": "dream",
        "createdAt": created_at.isoformat().replace("+00:00", "Z"),
        "result": result,
    }
