from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import secrets
import time
from typing import AsyncIterator

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api import analysis, auth, history
from app.core.config import BACKEND_ROOT, Settings
from app.core.errors import AppError, error_response
from app.core.middleware import RequestBodyLimitMiddleware
from app.db.session import create_database_engine, create_session_factory
from app.services.deepseek import DeepSeekService

PROJECT_ROOT = BACKEND_ROOT.parent
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
logger = logging.getLogger("star_dream.request")


def _validation_field_name(location: tuple[object, ...] | list[object]) -> str:
    field = str(location[-1]) if location else "request"
    if field in {"body", "query", "path"}:
        return "request"
    result: list[str] = []
    upper_next = False
    for character in field:
        if character == "_":
            upper_next = True
        else:
            result.append(character.upper() if upper_next else character)
            upper_next = False
    return "".join(result)


def _safe_validation_message(error: dict[str, object], field_name: str) -> str:
    error_type = str(error.get("type", ""))
    context = error.get("ctx") if isinstance(error.get("ctx"), dict) else {}
    if field_name == "email":
        return "邮箱格式不正确"
    if field_name == "username" and error_type == "string_pattern_mismatch":
        return "用户名须为 3–20 位英文字母、数字或下划线"
    if field_name == "birthDate":
        return "出生日期须为 1970-01-01 至 2010-12-31 内的有效日期"
    if field_name == "birthTime":
        return "出生时间须为 00:00–23:59 的 24 小时制时间"
    if field_name == "dreamTime":
        return "请填写有效且不晚于当前时间的做梦时间"
    if field_name == "gender":
        return "性别须选择男或女"
    if field_name == "relationshipStatus":
        return "情感状态须选择单身、恋爱或已婚"
    if field_name == "ageGroup":
        return "请选择规定的年龄区间"
    if field_name == "dream" and error_type in {"string_too_short", "string_too_long"}:
        return "梦境去首尾空白后须为 10–5000 个字符"
    if field_name in {"city", "occupation", "recentState", "focus"} and error_type == "string_too_short":
        return "此字段去除首尾空白后不能为空"
    if field_name in {"password", "confirmPassword"} and error_type in {
        "string_too_short",
        "string_too_long",
    }:
        return "密码须为 6–20 个字符"
    if error_type == "missing":
        return "此字段为必填项"
    if error_type == "string_too_short":
        minimum = context.get("min_length")
        return f"至少需要 {minimum} 个字符" if minimum else "长度不足"
    if error_type == "string_too_long":
        maximum = context.get("max_length")
        return f"不能超过 {maximum} 个字符" if maximum else "长度超出限制"
    if error_type == "literal_error":
        return "请选择有效选项"
    if error_type in {"date_from_datetime_parsing", "date_parsing"}:
        return "日期格式不正确"
    if error_type in {"string_pattern_mismatch", "value_error", "datetime_from_date_parsing"}:
        return "格式或取值不正确"
    return "字段值无效"


def create_app(
    settings: Settings | None = None,
    *,
    engine: AsyncEngine | None = None,
    http_transport=None,
) -> FastAPI:
    app_settings = settings or Settings.from_environment()
    database_engine = engine or create_database_engine(app_settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            transport=http_transport,
            timeout=httpx.Timeout(8.0),
            follow_redirects=False,
            trust_env=False,
        ) as http_client:
            app.state.http_client = http_client
            app.state.ai_service = DeepSeekService(app_settings, http_client)
            try:
                yield
            finally:
                if engine is None:
                    await database_engine.dispose()

    app = FastAPI(
        title="星梦智能助手 API",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.database_engine = database_engine
    app.state.session_factory = create_session_factory(database_engine)
    app.state.http_transport = http_transport
    app.include_router(auth.router)
    app.include_router(analysis.router)
    app.include_router(history.router)

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, error: AppError) -> Response:
        return error_response(error.status_code, error.code, error.message, error.data)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, error: RequestValidationError) -> Response:
        fields: dict[str, str] = {}
        for item in error.errors():
            field = _validation_field_name(item.get("loc", []))
            message = _safe_validation_message(item, field)
            fields[field] = message
        return error_response(
            422,
            "VALIDATION_ERROR",
            "请求参数不符合要求",
            {"fields": fields} if fields else None,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_request: Request, error: StarletteHTTPException) -> Response:
        if error.status_code == 404:
            return error_response(404, "NOT_FOUND", "未找到请求资源")
        if error.status_code == 405:
            return error_response(405, "METHOD_NOT_ALLOWED", "请求方式不受支持")
        return error_response(error.status_code, "REQUEST_FAILED", "请求无法完成")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _error: Exception) -> Response:
        route = request.scope.get("route")
        logger.error(
            "request_id=%s route=%s category=internal_error",
            getattr(request.state, "request_id", "unknown"),
            getattr(route, "path", "unmatched"),
        )
        return error_response(500, "INTERNAL_ERROR", "服务暂时不可用，请稍后重试")

    @app.middleware("http")
    async def audit_request(request: Request, call_next) -> Response:
        request_id = secrets.token_hex(8)
        request.state.request_id = request_id
        started_at = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            route = request.scope.get("route")
            route_path = getattr(route, "path", "unmatched")
            logger.error(
                "request_id=%s route=%s category=internal_error",
                request_id,
                route_path,
            )
            response = error_response(500, "INTERNAL_ERROR", "服务暂时不可用，请稍后重试")
        route = request.scope.get("route")
        route_path = getattr(route, "path", "unmatched")
        elapsed_ms = round((time.perf_counter() - started_at) * 1000)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        logger.info(
            "request_id=%s route=%s status=%s duration_ms=%s",
            request_id,
            route_path,
            response.status_code,
            elapsed_ms,
        )
        return response

    app.add_middleware(RequestBodyLimitMiddleware)

    if not FRONTEND_ROOT.is_dir():
        raise RuntimeError(f"frontend directory is missing: {FRONTEND_ROOT}")
    app.mount("/", StaticFiles(directory=FRONTEND_ROOT, html=True), name="frontend")
    return app


app = create_app()
