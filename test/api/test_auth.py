from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import StringIO
import logging

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session as SyncSession

from app.core.security import digest_session_token
from app.models import Session as LoginSession, User


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    token = response.json()["data"]["csrfToken"]
    return {"X-CSRF-Token": token, "Origin": "http://testserver"}


def registration_payload(**overrides: str) -> dict[str, str]:
    payload = {
        "username": "star_user",
        "password": "dream123",
        "confirmPassword": "dream123",
        "email": "star@example.test",
    }
    payload.update(overrides)
    return payload


def register(client: TestClient, **overrides: str):
    return client.post(
        "/api/auth/register",
        json=registration_payload(**overrides),
        headers=csrf_headers(client),
    )


def login(client: TestClient, username: str = "star_user", password: str = "dream123"):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
        headers=csrf_headers(client),
    )


def test_register_validates_format_mismatch_and_case_insensitive_username(client: TestClient) -> None:
    invalid_username = register(client, username="bad name")
    assert invalid_username.status_code == 422
    assert invalid_username.json()["code"] == "VALIDATION_ERROR"
    assert "username" in invalid_username.json()["data"]["fields"]

    mismatch = register(client, confirmPassword="different")
    assert mismatch.status_code == 422
    assert mismatch.json()["data"]["fields"]["confirmPassword"] == "两次输入的密码不一致"

    success = register(client)
    assert success.status_code == 201, success.json()
    assert success.json()["message"] == "注册成功，请登录"
    assert "password" not in str(success.json())

    duplicate = register(client, username="STAR_USER", email="other@example.test")
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "USERNAME_TAKEN"


def test_register_normalizes_email_and_reports_duplicate_email(client: TestClient) -> None:
    success = register(client, email="  Star@Example.Test  ")
    assert success.status_code == 201, success.json()

    duplicate = register(client, username="another_user", email="star@example.test")
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "EMAIL_TAKEN"

    invalid = register(client, username="third_user", email="not-an-email")
    assert invalid.status_code == 422
    assert invalid.json()["data"]["fields"]["email"] == "邮箱格式不正确"


def test_registration_requires_all_fields_and_only_persists_password_hash(client: TestClient) -> None:
    for field in ("username", "password", "confirmPassword", "email"):
        missing = registration_payload()
        missing.pop(field)
        response = client.post(
            "/api/auth/register", json=missing, headers=csrf_headers(client)
        )
        assert response.status_code == 422
        assert field in response.json()["data"]["fields"]

        empty = register(client, **{field: ""})
        assert empty.status_code == 422
        assert field in empty.json()["data"]["fields"]

    created = register(client)
    assert created.status_code == 201
    engine = create_engine(
        URL.create("sqlite", database=str(client.app.state.test_db_path))
    )
    try:
        with SyncSession(engine) as session:
            user = session.scalar(select(User).where(User.username == "star_user"))
            assert user is not None
            assert user.password_hash != "dream123"
            assert user.password_hash.startswith("$argon2id$")
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("username", "password", "expected_status", "invalid_field"),
    [
        ("abc", "123456", 201, None),
        ("u" * 20, "p" * 20, 201, None),
        ("ab", "123456", 422, "username"),
        ("u" * 21, "123456", 422, "username"),
        ("valid_user", "12345", 422, "password"),
        ("valid_user", "p" * 21, 422, "password"),
    ],
)
def test_register_inclusive_username_and_password_length_boundaries(
    client: TestClient,
    username: str,
    password: str,
    expected_status: int,
    invalid_field: str | None,
) -> None:
    response = client.post(
        "/api/auth/register",
        headers=csrf_headers(client),
        json={
            "username": username,
            "password": password,
            "confirmPassword": password,
            "email": f"{username}@example.test",
        },
    )
    assert response.status_code == expected_status
    if invalid_field:
        assert invalid_field in response.json()["data"]["fields"]
    else:
        assert response.json()["code"] == "OK"


def test_login_errors_are_uniform_and_logout_revokes_session(client: TestClient) -> None:
    registration = register(client)
    assert registration.status_code == 201, registration.json()

    missing_user = login(client, username="missing_user", password="badpass")
    wrong_password = login(client, password="wrongpass")
    assert missing_user.status_code == wrong_password.status_code == 401
    assert missing_user.json() == wrong_password.json()
    assert missing_user.json()["message"] == "用户名或密码错误"

    success = login(client)
    assert success.status_code == 200
    assert success.json()["data"]["user"]["username"] == "star_user"
    session_cookie = success.headers["set-cookie"].lower()
    assert "star_dream_session=" in session_cookie
    assert "httponly" in session_cookie
    assert "samesite=lax" in session_cookie
    current = client.get("/api/auth/me")
    assert current.status_code == 200
    spoofed = client.get("/api/auth/me", params={"user_id": "00000000-0000-0000-0000-000000000000"})
    assert spoofed.json()["data"]["user"]["id"] == current.json()["data"]["user"]["id"]

    logout = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_request_logs_do_not_include_password_or_session_token(client: TestClient) -> None:
    request_logger = logging.getLogger("star_dream.request")
    log_stream = StringIO()
    log_handler = logging.StreamHandler(log_stream)
    previous_level = request_logger.level
    previous_disabled = request_logger.disabled
    request_logger.setLevel(logging.INFO)
    request_logger.disabled = False
    request_logger.addHandler(log_handler)
    secret_password = "PrivatePass938"
    try:
        assert register(
            client,
            password=secret_password,
            confirmPassword=secret_password,
        ).status_code == 201
        assert login(
            client,
            password=secret_password,
        ).status_code == 200
        session_token = client.cookies.get("star_dream_session")
        assert session_token
    finally:
        request_logger.removeHandler(log_handler)
        request_logger.setLevel(previous_level)
        request_logger.disabled = previous_disabled

    entries = log_stream.getvalue()
    assert secret_password not in entries
    assert session_token not in entries
    assert "request_id=" in entries
    assert "route=/api/auth/login" in entries


def test_login_requires_non_empty_username_and_password(client: TestClient) -> None:
    for field in ("username", "password"):
        for missing_or_empty in ("missing", "empty"):
            payload = {"username": "star_user", "password": "dream123"}
            if missing_or_empty == "missing":
                payload.pop(field)
            else:
                payload[field] = ""
            response = client.post(
                "/api/auth/login", json=payload, headers=csrf_headers(client)
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]


def test_invalid_and_expired_session_cookies_are_rejected_and_expired_rows_removed(
    client: TestClient,
) -> None:
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    first_token = client.cookies.get("star_dream_session")
    assert first_token
    first_hash = digest_session_token(first_token)
    engine = create_engine(
        URL.create("sqlite", database=str(client.app.state.test_db_path))
    )
    try:
        with SyncSession(engine) as session:
            stored_hash = session.scalar(
                select(LoginSession.token_hash).where(LoginSession.token_hash == first_hash)
            )
            assert stored_hash == first_hash
            assert stored_hash != first_token
    finally:
        engine.dispose()

    invalid = client.get(
        "/api/auth/me", headers={"Cookie": "star_dream_session=not-a-session-token"}
    )
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "AUTH_REQUIRED"

    assert login(client).status_code == 200
    session_token = client.cookies.get("star_dream_session")
    assert session_token
    token_hash = digest_session_token(session_token)
    engine = create_engine(
        URL.create("sqlite", database=str(client.app.state.test_db_path))
    )
    try:
        with SyncSession(engine) as session:
            session.execute(
                update(LoginSession)
                .where(LoginSession.token_hash == token_hash)
                .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            session.commit()
    finally:
        engine.dispose()

    expired = client.get("/api/auth/me")
    assert expired.status_code == 401
    assert expired.json()["code"] == "AUTH_REQUIRED"
    engine = create_engine(
        URL.create("sqlite", database=str(client.app.state.test_db_path))
    )
    try:
        with SyncSession(engine) as session:
            assert session.scalar(
                select(LoginSession.id).where(LoginSession.token_hash == token_hash)
            ) is None
    finally:
        engine.dispose()


def test_protected_routes_and_csrf_reject_guest_requests(client: TestClient) -> None:
    for path in ("/api/auth/me",):
        response = client.get(path)
        assert response.status_code == 401
        assert response.json()["code"] == "AUTH_REQUIRED"
    assert client.get("/api/auth/me?user_id=somebody-else").status_code == 401

    response = client.post(
        "/api/auth/login",
        json={"username": "star_user", "password": "dream123"},
        headers={"Origin": "http://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_FAILED"

    assert register(client).status_code == 201
    no_token = client.post(
        "/api/auth/login",
        json={"username": "star_user", "password": "dream123"},
        headers={"Origin": "http://testserver"},
    )
    assert no_token.status_code == 403
    assert no_token.json()["code"] == "CSRF_FAILED"

    csrf = client.get("/api/auth/csrf").json()["data"]["csrfToken"]
    wrong_token = client.post(
        "/api/auth/login",
        json={"username": "star_user", "password": "dream123"},
        headers={"Origin": "http://testserver", "X-CSRF-Token": "wrong-token"},
    )
    assert wrong_token.status_code == 403
    assert wrong_token.json()["code"] == "CSRF_FAILED"

    cross_origin = client.get(
        "/api/auth/csrf", headers={"Origin": "http://evil.example"}
    )
    assert "access-control-allow-origin" not in cross_origin.headers


def test_root_serves_native_auth_and_home_shell(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "星梦智能助手" in response.text
    assert "注册" in response.text and "登录" in response.text
    assert "星座星盘分析" in response.text and "周公解梦" in response.text
    assert 'type="module" src="/js/app.js"' in response.text
    assert "cdn." not in response.text


def test_concurrent_duplicate_registration_is_resolved_by_database_constraint(client: TestClient) -> None:
    headers = csrf_headers(client)
    payloads = [
        registration_payload(email="race-one@example.test"),
        registration_payload(email="race-two@example.test"),
    ]

    def send(payload):
        return client.post("/api/auth/register", json=payload, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(send, payloads))
    assert sorted(response.status_code for response in responses) == [201, 409]
    conflict = next(response for response in responses if response.status_code == 409)
    assert conflict.json()["code"] == "USERNAME_TAKEN"


def test_api_rejects_request_body_over_32_kib(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        content=b"x" * (32 * 1024 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "32 KiB" in response.json()["data"]["fields"]["request"]


def test_unexpected_error_returns_safe_response_without_logging_exception_text(
    client: TestClient, monkeypatch
) -> None:
    from app.api import auth as auth_api

    request_logger = logging.getLogger("star_dream.request")
    log_stream = StringIO()
    log_handler = logging.StreamHandler(log_stream)
    previous_level = request_logger.level
    previous_disabled = request_logger.disabled
    request_logger.setLevel(logging.ERROR)
    request_logger.disabled = False
    request_logger.addHandler(log_handler)

    async def fail_authentication(*_args, **_kwargs):
        raise RuntimeError("sensitive request detail marker")

    monkeypatch.setattr(auth_api, "authenticate_user", fail_authentication)
    try:
        response = login(client)
    finally:
        request_logger.removeHandler(log_handler)
        request_logger.setLevel(previous_level)
        request_logger.disabled = previous_disabled

    assert response.status_code == 500
    assert response.json() == {
        "code": "INTERNAL_ERROR",
        "message": "服务暂时不可用，请稍后重试",
        "data": None,
    }
    assert "sensitive request detail marker" not in log_stream.getvalue()
    assert "category=internal_error" in log_stream.getvalue()

