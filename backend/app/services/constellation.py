from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import ConstellationRecord
from app.schemas.constellation import ConstellationRequest

DISCLAIMER = "仅供娱乐，不构成诊断或确定性预测。"
ANALYSIS_DEADLINE_SECONDS = 10


def sun_sign_for_date(birthday: date) -> str:
    month_day = (birthday.month, birthday.day)
    boundaries = (
        ((3, 21), (4, 19), "白羊座"),
        ((4, 20), (5, 20), "金牛座"),
        ((5, 21), (6, 20), "双子座"),
        ((6, 21), (7, 22), "巨蟹座"),
        ((7, 23), (8, 22), "狮子座"),
        ((8, 23), (9, 22), "处女座"),
        ((9, 23), (10, 22), "天秤座"),
        ((10, 23), (11, 21), "天蝎座"),
        ((11, 22), (12, 21), "射手座"),
        ((12, 22), (12, 31), "摩羯座"),
        ((1, 1), (1, 19), "摩羯座"),
        ((1, 20), (2, 18), "水瓶座"),
        ((2, 19), (3, 20), "双鱼座"),
    )
    for start, end, sign in boundaries:
        if start <= month_day <= end:
            return sign
    raise ValueError("unsupported calendar date")


async def analyze_constellation(
    session: AsyncSession,
    *,
    user_id: str,
    request_data: ConstellationRequest,
    ai_service,
) -> dict:
    deadline = asyncio.get_running_loop().time() + ANALYSIS_DEADLINE_SECONDS
    try:
        async with asyncio.timeout_at(deadline):
            model_result = await ai_service.generate_constellation(request_data)
            result = {
                "sunSign": sun_sign_for_date(request_data.birth_date),
                **model_result.model_dump(by_alias=True),
                "disclaimer": DISCLAIMER,
            }
            created_at = datetime.now(UTC)
            record = ConstellationRecord(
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
        "type": "constellation",
        "createdAt": created_at.isoformat().replace("+00:00", "Z"),
        "result": result,
    }
