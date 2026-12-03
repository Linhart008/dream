from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.schemas.dream import DreamRequest, DreamModelResult


def valid_request(**changes: object) -> dict[str, object]:
    value: dict[str, object] = {
        "dream": "我梦见自己在一片安静的海边散步",
        "dreamTime": (datetime.now(UTC) - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        "gender": "女",
        "ageGroup": "26–35",
        "occupation": "教师",
        "recentState": "最近工作节奏有些快，正在寻找休息的时间。",
        "focus": "工作与休息",
    }
    value.update(changes)
    return value


def test_dream_request_trims_and_accepts_exactly_ten_characters() -> None:
    request = DreamRequest.model_validate(valid_request(dream="  1234567890  "))
    assert request.dream == "1234567890"


@pytest.mark.parametrize("age_group", ["18–25", "26–35", "36–45", "46–55", "56+"])
def test_dream_request_accepts_each_documented_age_group(age_group: str) -> None:
    request = DreamRequest.model_validate(valid_request(ageGroup=age_group))
    assert request.age_group == age_group


def test_dream_request_enforces_documented_maximum_text_length() -> None:
    request = DreamRequest.model_validate(valid_request(dream="  " + "梦" * 5000 + "  "))
    assert len(request.dream) == 5000
    with pytest.raises(ValidationError):
        DreamRequest.model_validate(valid_request(dream="梦" * 5001))


def test_dream_request_rejects_short_text_missing_fields_bad_enums_and_future_time() -> None:
    invalid_requests = (
        valid_request(dream="  123456789  "),
        valid_request(gender="其他"),
        valid_request(ageGroup="25–35"),
        valid_request(dreamTime=(datetime.now(UTC) + timedelta(days=1)).isoformat()),
        valid_request(dreamTime="2026-12-02T12:00:00"),
        valid_request(focus=" "),
        valid_request(ageGroup="18-25"),
    )
    for value in invalid_requests:
        with pytest.raises(ValidationError):
            DreamRequest.model_validate(value)


def test_dream_result_requires_three_to_five_suggestions_and_known_rating() -> None:
    base = {
        "coreMeaning": "这段梦境或许映照着你最近需要一点安静。",
        "careerAngle": "给手头的事留出轻重缓急。",
        "loveAngle": "找个舒适的时刻说说心里话。",
        "healthAngle": "把休息放进日程，不必等到累了才停。",
        "suggestions": ["慢慢整理想法", "给自己留一点空白", "和信任的人聊聊"],
        "overallRating": "普通",
        "overallComment": "梦境可以成为观察心情的线索，不是预言。",
    }
    DreamModelResult.model_validate(base)
    for suggestions in (["只有两条", "不够"], ["一", "二", "三", "四", "五", "六"]):
        with pytest.raises(ValidationError):
            DreamModelResult.model_validate({**base, "suggestions": suggestions})
    with pytest.raises(ValidationError):
        DreamModelResult.model_validate({**base, "overallRating": "预示好运"})
