from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.constellation import ConstellationRequest
from app.services.constellation import sun_sign_for_date


@pytest.mark.parametrize(
    ("birthday", "expected"),
    [
        (date(1992, 3, 20), "双鱼座"),
        (date(1992, 3, 21), "白羊座"),
        (date(1992, 4, 19), "白羊座"),
        (date(1992, 4, 20), "金牛座"),
        (date(1992, 12, 21), "射手座"),
        (date(1992, 12, 22), "摩羯座"),
    ],
)
def test_sun_sign_uses_calendar_boundaries(birthday: date, expected: str) -> None:
    assert sun_sign_for_date(birthday) == expected


@pytest.mark.parametrize(
    ("birthday", "expected"),
    [
        (date(1992, 1, 20), "水瓶座"),
        (date(1992, 2, 19), "双鱼座"),
        (date(1992, 3, 21), "白羊座"),
        (date(1992, 4, 20), "金牛座"),
        (date(1992, 5, 21), "双子座"),
        (date(1992, 6, 21), "巨蟹座"),
        (date(1992, 7, 23), "狮子座"),
        (date(1992, 8, 23), "处女座"),
        (date(1992, 9, 23), "天秤座"),
        (date(1992, 10, 23), "天蝎座"),
        (date(1992, 11, 22), "射手座"),
        (date(1992, 12, 22), "摩羯座"),
    ],
)
def test_sun_sign_maps_all_twelve_calendar_intervals(birthday: date, expected: str) -> None:
    assert sun_sign_for_date(birthday) == expected


@pytest.mark.parametrize(
    ("birth_date", "birth_time"),
    [("1970-01-01", "00:00"), ("2010-12-31", "23:59")],
)
def test_constellation_request_accepts_both_inclusive_input_endpoints(
    birth_date: str, birth_time: str
) -> None:
    request = ConstellationRequest(
        birthDate=birth_date,
        birthTime=birth_time,
        city="上海",
        gender="男",
        relationshipStatus="已婚",
        occupation="教师",
        focus="生活状态",
    )
    assert request.birth_date.isoformat() == birth_date
    assert request.birth_time == birth_time


def test_constellation_request_trims_text_and_rejects_out_of_range_fields() -> None:
    valid = ConstellationRequest(
        birthDate="1970-01-01",
        birthTime="00:00",
        city="  上海  ",
        gender="女",
        relationshipStatus="单身",
        occupation="  设计师  ",
        focus="  事业  ",
    )
    assert valid.city == "上海"
    assert valid.occupation == "设计师"
    assert valid.focus == "事业"

    for changes in (
        {"birthDate": "1969-12-31"},
        {"birthDate": "2011-01-01"},
        {"birthTime": "24:00"},
        {"city": "  "},
        {"gender": "其他"},
        {"relationshipStatus": "分手"},
    ):
        request = {
            "birthDate": "1970-01-01",
            "birthTime": "00:00",
            "city": "上海",
            "gender": "女",
            "relationshipStatus": "单身",
            "occupation": "设计师",
            "focus": "事业",
            **changes,
        }
        with pytest.raises(ValidationError):
            ConstellationRequest.model_validate(request)
