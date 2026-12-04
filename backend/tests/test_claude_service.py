"""Unit tests for JSON parsing used by the model adapter."""

import json

from app.services.llm import parse_json_content


def test_parse_plain_json():
    assert parse_json_content(json.dumps({"key": "value"})) == {"key": "value"}


def test_parse_strips_markdown_fences():
    payload = {"answer": 42}
    fenced = f"```json\n{json.dumps(payload)}\n```"
    assert parse_json_content(fenced) == payload


def test_parse_raises_on_invalid_json():
    import pytest

    with pytest.raises(ValueError, match="Model returned invalid JSON"):
        parse_json_content("this is not json")


# ---------------------------------------------------------------------------
# _parse_csv_date
# ---------------------------------------------------------------------------


from app.routes.applications import _parse_csv_date  # noqa: E402
from datetime import date  # noqa: E402


def test_parse_csv_date_iso():
    assert _parse_csv_date("2024-01-15") == date(2024, 1, 15)


def test_parse_csv_date_us_slash():
    assert _parse_csv_date("01/15/2024") == date(2024, 1, 15)


def test_parse_csv_date_us_dash():
    assert _parse_csv_date("01-15-2024") == date(2024, 1, 15)


def test_parse_csv_date_whitespace():
    assert _parse_csv_date("  2024-06-01  ") == date(2024, 6, 1)


def test_parse_csv_date_invalid_falls_back_to_today():
    result = _parse_csv_date("not-a-date")
    assert result == date.today()
