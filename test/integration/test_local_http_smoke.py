from __future__ import annotations

import json
import socket
import threading
import time
import uuid
from pathlib import Path

import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL

from app.core.config import Settings
from app.main import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _start_server(app) -> tuple[uvicorn.Server, threading.Thread, str]:
    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="critical",
            access_log=False,
        )
    )
    thread = threading.Thread(target=server.run, name="star-dream-http-smoke", daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 8
    with httpx.Client(timeout=0.3, trust_env=False) as probe:
        while time.monotonic() < deadline:
            if not thread.is_alive():
                raise RuntimeError("Uvicorn smoke server exited during startup")
            try:
                response = probe.get(f"{base_url}/")
                if response.status_code == 200:
                    return server, thread, base_url
            except httpx.HTTPError:
                time.sleep(0.05)
    server.should_exit = True
    thread.join(timeout=2)
    raise RuntimeError("Uvicorn smoke server did not become ready")


def _stop_server(server: uvicorn.Server, thread: threading.Thread) -> None:
    server.should_exit = True
    thread.join(timeout=8)
    if thread.is_alive():
        server.force_exit = True
        thread.join(timeout=2)


def _mock_model_response(request: httpx.Request) -> httpx.Response:
    content = {
        "personality": "你敏锐而踏实，愿意把灵感慢慢变成行动。",
        "careerOutlook": "先整理轻重缓急，再稳步向前。",
        "loveOutlook": "给真诚沟通留一点空间。",
        "healthNote": "记得偶尔舒展肩颈。",
        "luckyColor": "薄荷绿",
        "luckyNumber": "6",
        "advice": "今天完成一件小事也很好。",
    }
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": json.dumps(content, ensure_ascii=False)},
                }
            ]
        },
        request=request,
    )


def _app_for_database(database_path: Path, model_handler):
    database_url = URL.create(
        "sqlite+aiosqlite", database=str(database_path)
    ).render_as_string(hide_password=False)
    settings = Settings(
        database_url=database_url,
        deepseek_api_key="integration-mock-only",
        deepseek_model="integration-mock-model",
    )
    return create_app(settings, http_transport=httpx.MockTransport(model_handler))


def test_same_origin_http_persistence_across_app_restart_and_session_revoke(tmp_path: Path) -> None:
    database_path = tmp_path / "local-http-smoke.db"
    migration = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
    migration.set_main_option(
        "sqlalchemy.url",
        URL.create("sqlite", database=str(database_path)).render_as_string(
            hide_password=False
        ),
    )
    command.upgrade(migration, "head")

    model_calls: list[httpx.Request] = []

    def model_handler(request: httpx.Request) -> httpx.Response:
        model_calls.append(request)
        return _mock_model_response(request)

    first_app = _app_for_database(database_path, model_handler)
    first_server, first_thread, first_origin = _start_server(first_app)
    second_server = None
    second_thread = None
    with httpx.Client(timeout=4, trust_env=False) as client:
        try:
            assert client.get(f"{first_origin}/").headers["content-type"].startswith("text/html")
            assert client.get(f"{first_origin}/js/app.js").status_code == 200
            assert client.get(f"{first_origin}/css/app.css").status_code == 200

            csrf = client.get(f"{first_origin}/api/auth/csrf")
            assert csrf.status_code == 200
            csrf_token = csrf.json()["data"]["csrfToken"]
            assert csrf.headers.get("cache-control") == "no-store"
            headers = {"Origin": first_origin, "X-CSRF-Token": csrf_token}

            username = f"http_{uuid.uuid4().hex[:12]}"
            registration = client.post(
                f"{first_origin}/api/auth/register",
                headers=headers,
                json={
                    "username": username,
                    "password": "SmokePass123",
                    "confirmPassword": "SmokePass123",
                    "email": f"{username}@example.test",
                },
            )
            assert registration.status_code == 201
            assert registration.json()["code"] == "OK"

            login = client.post(
                f"{first_origin}/api/auth/login",
                headers=headers,
                json={"username": username, "password": "SmokePass123"},
            )
            assert login.status_code == 200
            assert login.json()["data"]["user"]["username"] == username
            assert "httponly" in login.headers["set-cookie"].casefold()
            assert client.get(f"{first_origin}/api/auth/me").status_code == 200

            analysis = client.post(
                f"{first_origin}/api/analysis/constellation",
                headers=headers,
                json={
                    "birthDate": "1995-06-12",
                    "birthTime": "08:30",
                    "city": "上海",
                    "gender": "女",
                    "relationshipStatus": "单身",
                    "occupation": "设计师",
                    "focus": "工作与生活平衡",
                },
            )
            assert analysis.status_code == 201, analysis.text
            assert analysis.json()["code"] == "OK"
            record_id = analysis.json()["data"]["id"]
            assert analysis.json()["data"]["result"]["sunSign"] == "双子座"
            assert len(model_calls) == 1

            history_before_restart = client.get(f"{first_origin}/api/history")
            assert history_before_restart.status_code == 200
            assert [item["id"] for item in history_before_restart.json()["data"]["items"]] == [record_id]
            assert len(model_calls) == 1
        finally:
            _stop_server(first_server, first_thread)

        try:
            def forbidden_model_call(_request: httpx.Request) -> httpx.Response:
                raise AssertionError("history access must not call the model")

            second_app = _app_for_database(database_path, forbidden_model_call)
            second_server, second_thread, second_origin = _start_server(second_app)

            current_user = client.get(f"{second_origin}/api/auth/me")
            assert current_user.status_code == 200
            assert current_user.json()["data"]["user"]["username"] == username
            persisted_history = client.get(
                f"{second_origin}/api/history?type=constellation&page=1&pageSize=20"
            )
            assert persisted_history.status_code == 200
            assert persisted_history.json()["data"]["totalItems"] == 1
            assert persisted_history.json()["data"]["items"][0]["id"] == record_id

            headers = {"Origin": second_origin, "X-CSRF-Token": csrf_token}
            logout = client.post(f"{second_origin}/api/auth/logout", headers=headers)
            assert logout.status_code == 200
            assert client.get(f"{second_origin}/api/auth/me").status_code == 401
            assert client.get(f"{second_origin}/api/history").status_code == 401
        finally:
            if second_server is not None and second_thread is not None:
                _stop_server(second_server, second_thread)
