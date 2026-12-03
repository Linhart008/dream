from __future__ import annotations

from email_validator import EmailNotValidError, validate_email
from pydantic import Field, field_validator

from app.schemas.common import ApiSchema

class RegisterRequest(ApiSchema):
    username: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_]{3,20}$")
    password: str = Field(min_length=6, max_length=20)
    confirm_password: str = Field(min_length=6, max_length=20)
    email: str = Field(max_length=254)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        try:
            return validate_email(
                normalized,
                check_deliverability=False,
                test_environment=True,
            ).normalized.lower()
        except EmailNotValidError as error:
            raise ValueError("邮箱格式不正确") from error


class LoginRequest(ApiSchema):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UserPublic(ApiSchema):
    id: str
    username: str
