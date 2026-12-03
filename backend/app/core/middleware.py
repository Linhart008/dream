from __future__ import annotations

from typing import Any

from app.core.errors import error_response

MAX_API_BODY_BYTES = 32 * 1024


class RequestBodyLimitMiddleware:
    """Buffer small API writes and reject bodies above the documented limit."""

    def __init__(self, app, max_bytes: int = MAX_API_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict[str, Any], receive, send) -> None:
        if (
            scope.get("type") != "http"
            or scope.get("method") not in {"POST", "PUT", "PATCH"}
            or not str(scope.get("path", "")).startswith("/api/")
        ):
            await self.app(scope, receive, send)
            return

        content_length = self._content_length(scope.get("headers", []))
        if content_length is not None and content_length > self.max_bytes:
            await self._reject(scope, receive, send)
            return

        buffered_messages: list[dict[str, Any]] = []
        body_size = 0
        while True:
            message = await receive()
            if message.get("type") != "http.request":
                buffered_messages.append(message)
                break
            body_size += len(message.get("body", b""))
            if body_size > self.max_bytes:
                await self._reject(scope, receive, send)
                return
            buffered_messages.append(message)
            if not message.get("more_body", False):
                break

        next_message = 0

        async def replay_receive() -> dict[str, Any]:
            nonlocal next_message
            if next_message < len(buffered_messages):
                message = buffered_messages[next_message]
                next_message += 1
                return message
            return await receive()

        await self.app(scope, replay_receive, send)

    @staticmethod
    def _content_length(headers: list[tuple[bytes, bytes]]) -> int | None:
        for name, value in headers:
            if name.lower() == b"content-length":
                try:
                    return int(value)
                except ValueError:
                    return None
        return None

    async def _reject(self, scope, receive, send) -> None:
        response = error_response(
            422,
            "VALIDATION_ERROR",
            "请求参数不符合要求",
            {"fields": {"request": "请求体不能超过 32 KiB"}},
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        await response(scope, receive, send)
