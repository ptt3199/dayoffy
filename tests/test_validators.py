from datetime import datetime, timedelta

from app.core.validators import (
    calculate_leave_days,
    calculate_wfh_days,
    validate_future_dates,
    validate_time_range,
)


def test_past_date():
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    error = validate_future_dates(yesterday)
    assert error == "Date cannot be in the past."


def test_future_date():
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    error = validate_future_dates(tomorrow)
    assert error is None


def test_time_range_valid():
    error = validate_time_range("08:30", "16:30")
    assert error is None


def test_time_range_invalid_start():
    error = validate_time_range("07:00", "12:00")
    assert error is not None


def test_time_range_invalid_end():
    error = validate_time_range("13:00", "18:00")
    assert error is not None


def test_time_range_end_before_start():
    error = validate_time_range("10:00", "09:00")
    assert error is not None


def test_leave_days_calculation():
    # Mon to Sun (7 days, Sat/Sun excluded -> 5)
    days = calculate_leave_days("2023-10-02", "2023-10-08")
    assert days == 5.0


def test_leave_days_weekend_only():
    # Oct 7 (Sat) - Oct 8 (Sun)
    days = calculate_leave_days("2023-10-07", "2023-10-08")
    assert days == 0.0


def test_wfh_days_calculation():
    # Mon to Fri (5 days).
    # Exclude Mon (0) and Fri (4).
    # Should count Tue(1), Wed(2), Thu(3) -> 3 days.
    days = calculate_wfh_days("2023-10-02", "2023-10-06")
    assert days == 3.0


def test_wfh_default_days_only():
    # Mon (Oct 2)
    days = calculate_wfh_days("2023-10-02", "2023-10-02")
    assert days == 0.0
