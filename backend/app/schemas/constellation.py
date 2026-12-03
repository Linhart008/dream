from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import ApiSchema, to_camel

BIRTH_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ConstellationRequest(ApiSchema):
    birth_date: date
    birth_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    city: str = Field(min_length=1, max_length=100)
    gender: Literal["男", "女"]
    relationship_status: Literal["单身", "恋爱", "已婚"]
    occupation: str = Field(min_length=1, max_length=100)
    focus: str = Field(min_length=1, max_length=500)

    @field_validator("birth_date", mode="before")
    @classmethod
    def require_iso_date(cls, value: object) -> object:
        if not isinstance(value, str) or not BIRTH_DATE_PATTERN.fullmatch(value):
            raise ValueError("日期须使用 YYYY-MM-DD 格式")
        return value

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date_range(cls, value: date) -> date:
        if not date(1970, 1, 1) <= value <= date(2010, 12, 31):
            raise ValueError("出生日期须在 1970-01-01 至 2010-12-31 之间")
        return value

    @field_validator("city", "occupation", "focus", mode="before")
    @classmethod
    def trim_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ConstellationModelResult(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        str_strip_whitespace=True,
    )

    personality: str = Field(min_length=1)
    career_outlook: str = Field(min_length=1)
    love_outlook: str = Field(min_length=1)
    health_note: str = Field(min_length=1)
    lucky_color: str = Field(min_length=1)
    lucky_number: str = Field(min_length=1)
    advice: str = Field(min_length=1)
