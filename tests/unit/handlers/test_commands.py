from datetime import datetime, timedelta

from app.handlers.commands import parse_command_text


def test_parse_simple_leave_ddmmyy():
    text = "leave 251023 sick"
    result = parse_command_text(text)
    assert result is not None
    assert result["type"] == "leave"
    assert result["start_date"] == "2023-10-25"
    assert result["end_date"] == "2023-10-25"
    assert result["reason"] == "sick"


def test_parse_wfh_range_ddmmyy():
    text = "wfh 251023-261023 internet works"
    result = parse_command_text(text)
    assert result is not None
    assert result["type"] == "wfh"
    assert result["start_date"] == "2023-10-25"
    assert result["end_date"] == "2023-10-26"
    assert result["reason"] == "internet works"


def test_parse_range_cross_year():
    text = "leave 301225-060126 vacation"
    result = parse_command_text(text)
    assert result is not None
    assert result["type"] == "leave"
    assert result["start_date"] == "2025-12-30"
    assert result["end_date"] == "2026-01-06"


def test_parse_today():
    text = "leave today urgent"
    result = parse_command_text(text)
    today = datetime.now().strftime("%Y-%m-%d")
    assert result is not None
    assert result["start_date"] == today
    assert result["end_date"] == today
    assert result["reason"] == "urgent"


def test_parse_tomorrow():
    text = "wfh tomorrow dentist"
    result = parse_command_text(text)
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    assert result is not None
    assert result["start_date"] == tomorrow
    assert result["end_date"] == tomorrow


def test_parse_help():
    text = "help"
    result = parse_command_text(text)
    assert result is not None
    assert result["type"] == "help"


def test_parse_help_verbose():
    text = "help me please"
    result = parse_command_text(text)
    assert result is not None
    assert result["type"] == "help"


def test_invalid_date_format_iso():
    # YYYY-MM-DD is no longer supported
    text = "leave 2023-10-25"
    result = parse_command_text(text)
    assert result is None


def test_invalid_format_short():
    text = "leave 1012"
    result = parse_command_text(text)
    assert result is None
