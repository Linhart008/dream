from __future__ import annotations

from pathlib import Path

import pytest
import httpx
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client_builder(tmp_path: Path):
    project_root = Path(__file__).resolve().parents[2]
    next_database = 0

    def build_client(
        *,
        mock_handler=None,
        deepseek_api_key: str | None = None,
        deepseek_model: str | None = None,
    ) -> TestClient:
        nonlocal next_database
        database_path = tmp_path / f"api-test-{next_database}.db"
        next_database += 1
        migration_config = Config(str(project_root / "backend" / "alembic.ini"))
        migration_config.set_main_option(
            "sqlalchemy.url", f"sqlite:///{database_path.as_posix()}"
        )
        command.upgrade(migration_config, "head")
        database_url = URL.create(
            "sqlite+aiosqlite", database=str(database_path)
        ).render_as_string(hide_password=False)
        settings = Settings(
            database_url=database_url,
            deepseek_api_key=deepseek_api_key,
            deepseek_model=deepseek_model,
        )
        handler = mock_handler or (
            lambda request: httpx.Response(503, json={}, request=request)
        )
        app = create_app(settings, http_transport=httpx.MockTransport(handler))
        app.state.test_db_path = database_path
        return TestClient(app)

    return build_client


@pytest.fixture
def client(client_builder):
    with client_builder() as test_client:
        yield test_client


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    token = response.json()["data"]["csrfToken"]
    return {"X-CSRF-Token": token, "Origin": "http://testserver"}

