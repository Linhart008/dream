from __future__ import annotations

import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.constellation import ConstellationModelResult
from app.schemas.dream import DreamModelResult

T = TypeVar("T", bound=BaseModel)


class DeepSeekService:
    """One-request, no-retry DeepSeek Chat Completions client."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._client = client

    async def generate_constellation(self, request_data) -> ConstellationModelResult:
        context = request_data.model_dump(mode="json", by_alias=True)
        system_prompt = (
            "你是星梦智能助手的娱乐性星座解读助手。只解读太阳星座相关的性格与日常方向，"
            "语气温暖、有趣、克制，不要声称完整星盘，不做诊断、治疗建议或确定性预测。"
            "请严格输出 JSON，且只包含 personality、careerOutlook、loveOutlook、healthNote、"
            "luckyColor、luckyNumber、advice 七个非空字符串字段。healthNote 只能是轻松的生活提醒。"
        )
        return await self._request_model(
            system_prompt=system_prompt,
            context=context,
            result_model=ConstellationModelResult,
        )

    async def generate_dream(self, request_data) -> DreamModelResult:
        context = request_data.model_dump(mode="json", by_alias=True)
        system_prompt = (
            "你是星梦智能助手的周公解梦式娱乐陪伴助手。请温暖共情地回应用户的梦境，"
            "把梦作为感受和近期状态的可能线索，不要说成预言，不做诊断或治疗建议。"
            "请严格输出 JSON，且只包含 coreMeaning、careerAngle、loveAngle、healthAngle、"
            "suggestions、overallRating、overallComment。四段角度和整体评价须为非空字符串；"
            "suggestions 为 3 至 5 条非空建议；overallRating 只能是好梦、普通、需要注意。"
            "healthAngle 只能给轻松的生活提醒。"
        )
        return await self._request_model(
            system_prompt=system_prompt,
            context=context,
            result_model=DreamModelResult,
        )

    async def _request_model(self, *, system_prompt: str, context: dict, result_model: type[T]) -> T:
        if not self._settings.deepseek_api_key or not self._settings.deepseek_model:
            raise AppError(503, "AI_UNAVAILABLE", "分析服务暂不可用，请稍后重试")

        body = {
            "model": self._settings.deepseek_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": "请依据以下上下文生成符合要求的 JSON：\n"
                    + json.dumps(context, ensure_ascii=False, separators=(",", ":")),
                },
            ],
            "stream": False,
            "max_tokens": 1800,
            "response_format": {"type": "json_object"},
            "thinking": {"type": "disabled"},
        }
        try:
            response = await self._client.post(
                f"{self._settings.deepseek_base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._settings.deepseek_api_key}"},
                json=body,
            )
        except httpx.TimeoutException as error:
            raise AppError(504, "AI_TIMEOUT", "分析超时，请稍后重试") from error
        except httpx.HTTPError as error:
            raise AppError(503, "AI_UNAVAILABLE", "分析服务暂不可用，请稍后重试") from error

        if not response.is_success:
            raise AppError(503, "AI_UNAVAILABLE", "分析服务暂不可用，请稍后重试")

        try:
            upstream_data = response.json()
        except (ValueError, json.JSONDecodeError) as error:
            raise AppError(502, "AI_INVALID_RESPONSE", "暂时无法读取分析结果，请稍后重试") from error

        choices = upstream_data.get("choices") if isinstance(upstream_data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        if finish_reason != "stop" or not isinstance(content, str) or not content.strip():
            raise AppError(502, "AI_INVALID_RESPONSE", "暂时无法读取分析结果，请稍后重试")

        try:
            parsed_content = json.loads(content)
            return result_model.model_validate(parsed_content)
        except (json.JSONDecodeError, TypeError, ValidationError) as error:
            raise AppError(502, "AI_INVALID_RESPONSE", "暂时无法读取分析结果，请稍后重试") from error
