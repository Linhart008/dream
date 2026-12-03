from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


@dataclass(slots=True)
class AppError(Exception):
    status_code: int
    code: str
    message: str
    data: Any = None

    def __str__(self) -> str:
        return self.code


def success_response(code: str, message: str, data: Any) -> dict[str, Any]:
    return {"code": code, "message": message, "data": jsonable_encoder(data)}


def error_response(
    status_code: int, code: str, message: str, data: Any = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder({"code": code, "message": message, "data": data}),
    )
