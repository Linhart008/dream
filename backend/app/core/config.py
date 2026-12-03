from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.engine import URL

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    app_env: str = "development"
    deepseek_api_key: str | None = field(default=None, repr=False)
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str | None = None

    @property
    def secure_cookie(self) -> bool:
        return self.app_env.casefold() in {"production", "prod"}

    @classmethod
    def from_environment(cls) -> Settings:
        default_database_url = URL.create(
            "sqlite+aiosqlite", database=str(BACKEND_ROOT / "star_dream.db")
        ).render_as_string(hide_password=False)
        database_url = os.getenv("DATABASE_URL", "").strip() or default_database_url
        base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
        return cls(
            database_url=database_url,
            app_env=os.getenv("APP_ENV", "development").strip(),
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY") or None,
            deepseek_base_url=base_url.rstrip("/"),
            deepseek_model=os.getenv("DEEPSEEK_MODEL") or None,
        )
