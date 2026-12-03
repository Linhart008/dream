from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session as SyncSession

from app.models import ConstellationRecord, DreamRecord, User


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["data"]["csrfToken"], "Origin": "http://testserver"}


def register(client: TestClient, username: str, email: str) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": "dream123",
            "confirmPassword": "dream123",
            "email": email,
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.json()


def login(client: TestClient, username: str) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "dream123"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200


def seed_records(client: TestClient, username: str, count: int) -> list[str]:
    engine = create_engine(URL.create("sqlite", database=str(client.app.state.test_db_path)))
    record_ids: list[str] = []
    try:
        with SyncSession(engine) as session:
            user = session.scalar(select(User).where(User.username == username))
            assert user is not None
            created_at = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
            for index in range(count):
                record_id = str(uuid.uuid4())
                record_ids.append(record_id)
                result = {
                    "sunSign": "金牛座",
                    "personality": f"星座结果 {index}",
                    "careerOutlook": "轻松的事业建议",
                    "loveOutlook": "轻松的感情建议",
                    "healthNote": "记得休息",
                    "luckyColor": "海盐青",
                    "luckyNumber": "6",
                    "advice": "慢慢来",
                    "disclaimer": "仅供娱乐，不构成诊断或确定性预测。",
                }
                if index % 2:
                    session.add(
                        DreamRecord(
                            id=record_id,
                            user_id=user.id,
                            created_at=created_at + timedelta(seconds=index // 2),
                            result_json=json.dumps({"coreMeaning": f"梦境结果 {index}", **result}),
                        )
                    )
                else:
                    session.add(
                        ConstellationRecord(
                            id=record_id,
                            user_id=user.id,
                            created_at=created_at + timedelta(seconds=index // 2),
                            result_json=json.dumps(result),
                        )
                    )
            session.commit()
    finally:
        engine.dispose()
    return record_ids


def test_history_requires_login_and_returns_empty_state(client: TestClient) -> None:
    guest = client.get("/api/history")
    assert guest.status_code == 401
    assert guest.json()["code"] == "AUTH_REQUIRED"

    register(client, "history_user", "history@example.test")
    login(client, "history_user")
    response = client.get("/api/history")
    assert response.status_code == 200
    assert response.json()["data"] == {
        "items": [],
        "page": 1,
        "pageSize": 20,
        "totalItems": 0,
        "totalPages": 0,
        "sort": "createdAt:desc,id:desc",
    }


def test_history_filters_and_paginates_in_stable_descending_order(client_builder) -> None:
    model_calls: list[httpx.Request] = []

    def forbidden_model_call(request: httpx.Request) -> httpx.Response:
        model_calls.append(request)
        return httpx.Response(500, request=request)

    with client_builder(mock_handler=forbidden_model_call) as client:
        register(client, "history_user", "history@example.test")
        login(client, "history_user")
        record_ids = seed_records(client, "history_user", 25)

        page_one = client.get("/api/history", params={"type": "all", "page": 1, "pageSize": 20})
        page_two = client.get("/api/history", params={"type": "all", "page": 2, "pageSize": 20})
        assert page_one.status_code == page_two.status_code == 200
        first = page_one.json()["data"]
        second = page_two.json()["data"]
        assert first["totalItems"] == 25 and first["totalPages"] == 2
        assert len(first["items"]) == 20 and len(second["items"]) == 5
        paged_ids = [item["id"] for item in first["items"] + second["items"]]
        assert len(set(paged_ids)) == 25
        assert set(paged_ids) == set(record_ids)
        ordered_items = first["items"] + second["items"]
        order_keys = [(item["createdAt"], item["id"]) for item in ordered_items]
        assert order_keys == sorted(order_keys, reverse=True)
        assert first["sort"] == "createdAt:desc,id:desc"

        dream_page = client.get("/api/history", params={"type": "dream"})
        constellation_page = client.get("/api/history", params={"type": "constellation"})
        assert dream_page.json()["data"]["totalItems"] == 12
        assert all(item["type"] == "dream" for item in dream_page.json()["data"]["items"])
        assert constellation_page.json()["data"]["totalItems"] == 13
        assert all(item["type"] == "constellation" for item in constellation_page.json()["data"]["items"])
        assert client.get("/api/history", params={"type": "unsupported"}).status_code == 422
        assert client.get("/api/history", params={"pageSize": 21}).status_code == 422
        assert not model_calls


def test_history_details_are_private_and_missing_matches_foreign_record(client: TestClient) -> None:
    register(client, "user_alpha", "alpha@example.test")
    login(client, "user_alpha")
    alpha_id = seed_records(client, "user_alpha", 1)[0]
    alpha_detail = client.get(f"/api/history/{alpha_id}")
    assert alpha_detail.status_code == 200
    assert alpha_detail.json()["data"]["id"] == alpha_id

    logout = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert logout.status_code == 200
    register(client, "user_beta", "beta@example.test")
    login(client, "user_beta")
    beta_id = seed_records(client, "user_beta", 1)[0]

    beta_list = client.get("/api/history")
    assert [item["id"] for item in beta_list.json()["data"]["items"]] == [beta_id]
    foreign = client.get(f"/api/history/{alpha_id}")
    missing = client.get(f"/api/history/{uuid.uuid4()}")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()

    logout = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert logout.status_code == 200
    assert client.get("/api/history").status_code == 401
