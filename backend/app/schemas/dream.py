from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ApiSchema, to_camel


class DreamRequest(ApiSchema):
    dream: str = Field(min_length=10, max_length=5000)
    dream_time: datetime
    gender: Literal["男", "女"]
    age_group: Literal["18–25", "26–35", "36–45", "46–55", "56+"]
    occupation: str = Field(min_length=1, max_length=100)
    recent_state: str = Field(min_length=1, max_length=1000)
    focus: str = Field(min_length=1, max_length=500)

    @field_validator("dream", "occupation", "recent_state", "focus", mode="before")
    @classmethod
    def trim_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("dream_time")
    @classmethod
    def require_past_timezone_aware_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("做梦时间须包含时区")
        utc_value = value.astimezone(UTC)
        if utc_value > datetime.now(UTC):
            raise ValueError("做梦时间不能晚于当前时间")
        return utc_value


class DreamModelResult(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        str_strip_whitespace=True,
    )

    core_meaning: str = Field(min_length=1)
    career_angle: str = Field(min_length=1)
    love_angle: str = Field(min_length=1)
    health_angle: str = Field(min_length=1)
    suggestions: list[str] = Field(min_length=3, max_length=5)
    overall_rating: Literal["好梦", "普通", "需要注意"]
    overall_comment: str = Field(min_length=1)

    @field_validator("suggestions")
    @classmethod
    def require_non_empty_suggestions(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("建议内容不能为空")
        return normalized
