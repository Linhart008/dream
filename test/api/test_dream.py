from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session as SyncSession

from app.models import DreamRecord

TEST_KEY = "test-only-key"
TEST_MODEL = "test-model"


def dream_model_content() -> dict[str, object]:
    return {
        "coreMeaning": "这段梦境或许映照着你最近需要一点安静。",
        "careerAngle": "给手头的事留出轻重缓急。",
        "loveAngle": "找个舒适的时刻说说心里话。",
        "healthAngle": "把休息放进日程，不必等到累了才停。",
        "suggestions": ["慢慢整理想法", "给自己留一点空白", "和信任的人聊聊"],
        "overallRating": "普通",
        "overallComment": "梦境可以成为观察心情的线索，不是预言。",
    }


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["data"]["csrfToken"], "Origin": "http://testserver"}


def register_and_login(client: TestClient) -> None:
    payload = {
        "username": "dream_user",
        "password": "dream123",
        "confirmPassword": "dream123",
        "email": "dream@example.test",
    }
    assert client.post("/api/auth/register", json=payload, headers=csrf_headers(client)).status_code == 201
    response = client.post(
        "/api/auth/login",
        json={"username": "dream_user", "password": "dream123"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200


def valid_payload(**changes: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "dream": "我梦见自己在一片安静的海边散步",
        "dreamTime": (datetime.now(UTC) - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        "gender": "女",
        "ageGroup": "26–35",
        "occupation": "教师",
        "recentState": "最近工作节奏有些快，正在寻找休息的时间。",
        "focus": "工作与休息",
    }
    payload.update(changes)
    return payload


def valid_model_response(request: httpx.Request) -> httpx.Response:
    content = dream_model_content()
    return httpx.Response(
        200,
        json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content, ensure_ascii=False)}}]},
        request=request,
    )


def dream_records(client: TestClient) -> list[DreamRecord]:
    engine = create_engine(URL.create("sqlite", database=str(client.app.state.test_db_path)))
    try:
        with SyncSession(engine) as session:
            return list(session.scalars(select(DreamRecord)))
    finally:
        engine.dispose()


def test_dream_requires_login_and_rejects_invalid_fields_without_model_call(client_builder) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return valid_model_response(request)

    with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        response = client.post("/api/analysis/dream", json=valid_payload(), headers=csrf_headers(client))
        assert response.status_code == 401
        register_and_login(client)
        response = client.post(
            "/api/analysis/dream",
            json=valid_payload(dream="  123456789  ", gender="其他", ageGroup="25–35", focus=" "),
            headers=csrf_headers(client),
        )
        assert response.status_code == 422
        fields = response.json()["data"]["fields"]
        assert {"dream", "gender", "ageGroup", "focus"}.issubset(fields)
        assert not calls
        assert dream_records(client) == []


def test_dream_rejects_each_missing_and_blank_required_field(client_builder) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return valid_model_response(request)

    with client_builder(
        mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL
    ) as client:
        register_and_login(client)
        for field in (
            "dream",
            "dreamTime",
            "gender",
            "ageGroup",
            "occupation",
            "recentState",
            "focus",
        ):
            payload = valid_payload()
            payload.pop(field)
            response = client.post(
                "/api/analysis/dream",
                json=payload,
                headers=csrf_headers(client),
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]

        for field in ("occupation", "recentState", "focus"):
            response = client.post(
                "/api/analysis/dream",
                json=valid_payload(**{field: "  "}),
                headers=csrf_headers(client),
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]

        assert not calls


def test_dream_success_returns_validated_result_and_stores_no_original_input(client_builder) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return valid_model_response(request)

    with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        register_and_login(client)
        response = client.post("/api/analysis/dream", json=valid_payload(), headers=csrf_headers(client))
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["type"] == "dream"
        assert data["result"]["overallRating"] == "普通"
        assert len(data["result"]["suggestions"]) == 3
        assert data["result"]["disclaimer"] == "仅供娱乐，不构成诊断或确定性预测。"
        assert set(data["result"]) == {
            "coreMeaning",
            "careerAngle",
            "loveAngle",
            "healthAngle",
            "suggestions",
            "overallRating",
            "overallComment",
            "disclaimer",
        }
        assert len(calls) == 1
        assert calls[0].url.path.endswith("/chat/completions")
        rows = dream_records(client)
        assert len(rows) == 1
        assert "海边散步" not in rows[0].result_json
        assert "工作与休息" not in rows[0].result_json


def test_dream_invalid_model_structure_is_not_saved(client_builder) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": json.dumps(
                                {
                                    "coreMeaning": "寓意",
                                    "careerAngle": "事业",
                                    "loveAngle": "感情",
                                    "healthAngle": "健康",
                                    "suggestions": ["一", "二"],
                                    "overallRating": "普通",
                                    "overallComment": "评价",
                                }
                            )
                        },
                    }
                ]
            },
            request=request,
        )

    with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        register_and_login(client)
        response = client.post("/api/analysis/dream", json=valid_payload(), headers=csrf_headers(client))
        assert response.status_code == 502
        assert response.json()["code"] == "AI_INVALID_RESPONSE"
        assert dream_records(client) == []
        assert len(calls) == 1


def test_dream_rejects_malformed_wrong_type_and_invalid_rating_without_retry(client_builder) -> None:
    valid_content = dream_model_content()
    invalid_contents = [
        ("", "stop"),
        ("not-json", "stop"),
        (json.dumps({key: value for key, value in valid_content.items() if key != "coreMeaning"}), "stop"),
        (json.dumps({**valid_content, "coreMeaning": ["类型错误"]}, ensure_ascii=False), "stop"),
        (json.dumps({**valid_content, "overallRating": "预示好运"}, ensure_ascii=False), "stop"),
        (json.dumps({**valid_content, "suggestions": ["一", "二", "三", "四", "五", "六"]}, ensure_ascii=False), "stop"),
        (json.dumps(valid_content, ensure_ascii=False), "length"),
    ]
    for content, finish_reason in invalid_contents:
        calls: list[httpx.Request] = []

        def handler(request: httpx.Request, *, answer=content, finish=finish_reason) -> httpx.Response:
            calls.append(request)
            return httpx.Response(
                200,
                json={"choices": [{"finish_reason": finish, "message": {"content": answer}}]},
                request=request,
            )

        with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
            register_and_login(client)
            response = client.post("/api/analysis/dream", json=valid_payload(), headers=csrf_headers(client))
            assert response.status_code == 502
            assert response.json()["code"] == "AI_INVALID_RESPONSE"
            assert dream_records(client) == []
            assert len(calls) == 1


@pytest.mark.parametrize(
    ("failure", "expected_status", "expected_code"),
    [
        ("timeout", 504, "AI_TIMEOUT"),
        ("network", 503, "AI_UNAVAILABLE"),
        ("upstream", 503, "AI_UNAVAILABLE"),
    ],
)
def test_dream_upstream_failures_do_not_retry_or_save(
    client_builder, failure: str, expected_status: int, expected_code: str
) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        if failure == "network":
            raise httpx.ConnectError("synthetic network error", request=request)
        return httpx.Response(429, json={"detail": "sensitive upstream body"}, request=request)

    with client_builder(
        mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL
    ) as client:
        register_and_login(client)
        response = client.post(
            "/api/analysis/dream",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == expected_status
        assert response.json()["code"] == expected_code
        assert "sensitive upstream body" not in response.text
        assert dream_records(client) == []
        assert len(calls) == 1


def test_dream_total_deadline_returns_timeout_without_saving(client_builder, monkeypatch) -> None:
    from app.services import dream as dream_service

    with client_builder() as client:
        register_and_login(client)
        monkeypatch.setattr(dream_service, "ANALYSIS_DEADLINE_SECONDS", 0.01)

        async def slow_model(_request_data):
            await asyncio.sleep(0.1)

        client.app.state.ai_service.generate_dream = slow_model
        response = client.post("/api/analysis/dream", json=valid_payload(), headers=csrf_headers(client))
        assert response.status_code == 504
        assert response.json()["code"] == "AI_TIMEOUT"
        assert dream_records(client) == []
