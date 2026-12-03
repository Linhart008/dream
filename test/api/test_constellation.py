from __future__ import annotations

import asyncio
import json
import logging
from io import StringIO

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session as SyncSession

from app.models import ConstellationRecord

TEST_KEY = "test-only-key"
TEST_MODEL = "test-model"


def constellation_model_content() -> dict[str, str]:
    return {
        "personality": "你敏锐而踏实，愿意把灵感慢慢变成现实。",
        "careerOutlook": "适合先整理优先级，再稳步推进手上的计划。",
        "loveOutlook": "给真诚的交流留一点空间，不必急着下结论。",
        "healthNote": "记得让眼睛和肩颈也有片刻放松。",
        "luckyColor": "薄荷绿",
        "luckyNumber": "6",
        "advice": "今天完成一件小事，也算向目标前进。",
    }


def csrf_headers(client: TestClient) -> dict[str, str]:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {
        "X-CSRF-Token": response.json()["data"]["csrfToken"],
        "Origin": "http://testserver",
    }


def register_and_login(client: TestClient) -> None:
    payload = {
        "username": "star_user",
        "password": "dream123",
        "confirmPassword": "dream123",
        "email": "star@example.test",
    }
    assert client.post("/api/auth/register", json=payload, headers=csrf_headers(client)).status_code == 201
    response = client.post(
        "/api/auth/login",
        json={"username": "star_user", "password": "dream123"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 200


def valid_payload(**overrides: str) -> dict[str, str]:
    payload = {
        "birthDate": "1992-04-20",
        "birthTime": "09:30",
        "city": "上海",
        "gender": "女",
        "relationshipStatus": "单身",
        "occupation": "设计师",
        "focus": "事业与生活平衡",
    }
    payload.update(overrides)
    return payload


def valid_model_response(request: httpx.Request) -> httpx.Response:
    content = constellation_model_content()
    return httpx.Response(
        200,
        json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content, ensure_ascii=False)}}]},
        request=request,
    )


def record_count(client: TestClient) -> tuple[int, list[str]]:
    database_path = client.app.state.test_db_path
    engine = create_engine(URL.create("sqlite", database=str(database_path)))
    try:
        with SyncSession(engine) as session:
            records = list(session.scalars(select(ConstellationRecord)))
            return len(records), [record.result_json for record in records]
    finally:
        engine.dispose()


def test_constellation_requires_auth_and_validates_all_input_fields(client_builder) -> None:
    with client_builder(mock_handler=valid_model_response, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == 401
        assert response.json()["code"] == "AUTH_REQUIRED"

        register_and_login(client)
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(birthDate="1969-12-31", birthTime="24:00", city=" ", gender="其他"),
            headers=csrf_headers(client),
        )
        assert response.status_code == 422
        fields = response.json()["data"]["fields"]
        assert {"birthDate", "birthTime", "city", "gender"}.issubset(fields)


def test_constellation_rejects_each_missing_and_blank_required_field(client_builder) -> None:
    with client_builder() as client:
        register_and_login(client)
        for field in (
            "birthDate",
            "birthTime",
            "city",
            "gender",
            "relationshipStatus",
            "occupation",
            "focus",
        ):
            payload = valid_payload()
            payload.pop(field)
            response = client.post(
                "/api/analysis/constellation",
                json=payload,
                headers=csrf_headers(client),
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]

        for field in ("city", "occupation", "focus"):
            response = client.post(
                "/api/analysis/constellation",
                json=valid_payload(**{field: "  "}),
                headers=csrf_headers(client),
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]

        for field, value in (
            ("gender", "其他"),
            ("relationshipStatus", "分手"),
            ("birthDate", "1970-02-30"),
            ("birthTime", "12:00:00"),
        ):
            response = client.post(
                "/api/analysis/constellation",
                json=valid_payload(**{field: value}),
                headers=csrf_headers(client),
            )
            assert response.status_code == 422
            assert field in response.json()["data"]["fields"]


@pytest.mark.parametrize(
    ("birth_date", "birth_time"),
    [("1970-01-01", "00:00"), ("2010-12-31", "23:59")],
)
def test_constellation_accepts_inclusive_date_and_time_boundaries(
    client_builder, birth_date: str, birth_time: str
) -> None:
    with client_builder(
        mock_handler=valid_model_response,
        deepseek_api_key=TEST_KEY,
        deepseek_model=TEST_MODEL,
    ) as client:
        register_and_login(client)
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(birthDate=birth_date, birthTime=birth_time),
            headers=csrf_headers(client),
        )
        assert response.status_code == 201, response.json()
        assert response.json()["code"] == "OK"
        assert response.json()["data"]["result"]["sunSign"] == "摩羯座"


def test_constellation_computes_sun_sign_and_persists_only_successful_result(client_builder) -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return valid_model_response(request)

    with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        register_and_login(client)
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["type"] == "constellation"
        assert data["result"]["sunSign"] == "金牛座"
        assert data["result"]["personality"]
        assert data["result"]["disclaimer"] == "仅供娱乐，不构成诊断或确定性预测。"
        assert set(data["result"]) == {
            "sunSign",
            "personality",
            "careerOutlook",
            "loveOutlook",
            "healthNote",
            "luckyColor",
            "luckyNumber",
            "advice",
            "disclaimer",
        }
        assert len(captured) == 1
        assert captured[0].headers["authorization"] == f"Bearer {TEST_KEY}"
        assert captured[0].url.path.endswith("/chat/completions")
        model_request = json.loads(captured[0].content)
        assert model_request["response_format"] == {"type": "json_object"}
        assert model_request["thinking"] == {"type": "disabled"}
        assert model_request["stream"] is False and model_request["max_tokens"] == 1800
        assert "sunSign" not in model_request["messages"][1]["content"]

        count, saved_results = record_count(client)
        assert count == 1
        assert "上海" not in saved_results[0]
        assert "事业与生活平衡" not in saved_results[0]
        assert json.loads(saved_results[0])["sunSign"] == "金牛座"


def test_constellation_unavailable_or_invalid_model_response_never_succeeds(client_builder) -> None:
    calls: list[httpx.Request] = []

    def invalid_handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]},
            request=request,
        )

    with client_builder(mock_handler=invalid_handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
        register_and_login(client)
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == 502
        assert response.json()["code"] == "AI_INVALID_RESPONSE"
        assert record_count(client)[0] == 0
        assert len(calls) == 1

    unconfigured_calls: list[httpx.Request] = []
    with client_builder(
        mock_handler=lambda request: unconfigured_calls.append(request) or valid_model_response(request)
    ) as client:
        register_and_login(client)
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == 503
        assert response.json()["code"] == "AI_UNAVAILABLE"
        assert record_count(client)[0] == 0
        assert not unconfigured_calls


def test_constellation_rejects_empty_malformed_truncated_and_wrong_schema_answers(client_builder) -> None:
    valid_content = constellation_model_content()
    malformed_answers = [
        ("", "stop"),
        ("not-json", "stop"),
        (json.dumps({"personality": "只返回一部分"}), "stop"),
        (json.dumps({**valid_content, "careerOutlook": 5}), "stop"),
        (json.dumps({**valid_content, "sunSign": "天秤座"}), "stop"),
        (json.dumps(valid_content, ensure_ascii=False), "length"),
    ]
    request_logger = logging.getLogger("star_dream.request")
    log_stream = StringIO()
    log_handler = logging.StreamHandler(log_stream)
    previous_level = request_logger.level
    previous_disabled = request_logger.disabled
    request_logger.setLevel(logging.INFO)
    request_logger.disabled = False
    request_logger.addHandler(log_handler)
    try:
        for content, finish_reason in malformed_answers:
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
                response = client.post(
                    "/api/analysis/constellation",
                    json=valid_payload(),
                    headers=csrf_headers(client),
                )
                assert response.status_code == 502
                assert response.json()["code"] == "AI_INVALID_RESPONSE"
                assert record_count(client)[0] == 0
                assert len(calls) == 1
    finally:
        request_logger.removeHandler(log_handler)
        request_logger.setLevel(previous_level)
        request_logger.disabled = previous_disabled

    log_output = log_stream.getvalue()
    assert TEST_KEY not in log_output
    assert "not-json" not in log_output
    assert "事业与生活平衡" not in log_output
    assert "dream123" not in log_output


def test_constellation_maps_upstream_timeout_and_network_errors_without_retry(client_builder) -> None:
    cases = [
        ("timeout", 504, "AI_TIMEOUT"),
        ("network", 503, "AI_UNAVAILABLE"),
        ("upstream", 503, "AI_UNAVAILABLE"),
    ]
    for error_kind, expected_status, expected_code in cases:
        calls: list[httpx.Request] = []

        def handler(request: httpx.Request, *, kind=error_kind) -> httpx.Response:
            calls.append(request)
            if kind == "timeout":
                raise httpx.ReadTimeout("fake timeout", request=request)
            if kind == "network":
                raise httpx.ConnectError("fake connection failure", request=request)
            return httpx.Response(429, json={"detail": "upstream private body"}, request=request)

        with client_builder(mock_handler=handler, deepseek_api_key=TEST_KEY, deepseek_model=TEST_MODEL) as client:
            register_and_login(client)
            response = client.post(
                "/api/analysis/constellation",
                json=valid_payload(),
                headers=csrf_headers(client),
            )
            assert response.status_code == expected_status
            assert response.json()["code"] == expected_code
            assert "upstream private body" not in response.text
            assert record_count(client)[0] == 0
            assert len(calls) == 1


def test_constellation_total_deadline_returns_timeout_without_saving(client_builder, monkeypatch) -> None:
    from app.services import constellation as constellation_service

    with client_builder() as client:
        register_and_login(client)
        monkeypatch.setattr(constellation_service, "ANALYSIS_DEADLINE_SECONDS", 0.01)

        async def slow_model(_request_data):
            await asyncio.sleep(0.1)

        client.app.state.ai_service.generate_constellation = slow_model
        response = client.post(
            "/api/analysis/constellation",
            json=valid_payload(),
            headers=csrf_headers(client),
        )
        assert response.status_code == 504
        assert response.json()["code"] == "AI_TIMEOUT"
        assert record_count(client)[0] == 0
