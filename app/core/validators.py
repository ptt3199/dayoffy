from datetime import datetime, time, timedelta

VISUAL_DATE_FORMAT = "%Y-%m-%d"
WORK_START_TIME = time(8, 0)
WORK_END_TIME = time(17, 0)


def validate_future_dates(start_date_str: str) -> str | None:
    """
    Validates that the start date is not in the past.
    """
    try:
        start = datetime.strptime(start_date_str, VISUAL_DATE_FORMAT).date()
        today = datetime.now().date()
        if start < today:
            return "Date cannot be in the past."
    except ValueError:
        return "Invalid date format."
    return None


def validate_time_range(start_time_str: str, end_time_str: str) -> str | None:
    """
    Validates that the time range is within working hours (08:00 - 17:00).
    """
    try:
        t_start = datetime.strptime(start_time_str, "%H:%M").time()
        t_end = datetime.strptime(end_time_str, "%H:%M").time()

        if t_start < WORK_START_TIME or t_end > WORK_END_TIME:
            return "Time must be within working hours (08:00 - 17:00)."

        if t_start >= t_end:
            return "End time must be after start time."

    except ValueError:
        return "Invalid time format."
    return None


def calculate_leave_days(start_date_str: str, end_date_str: str) -> float:
    """
    Calculates total leave days excluding Saturdays and Sundays.
    """
    start = datetime.strptime(start_date_str, VISUAL_DATE_FORMAT).date()
    end = datetime.strptime(end_date_str, VISUAL_DATE_FORMAT).date()

    total_days = 0.0
    current = start
    while current <= end:
        # 5 = Saturday, 6 = Sunday
        if current.weekday() < 5:
            total_days += 1.0
        current += timedelta(days=1)

    return total_days


def calculate_wfh_days(start_date_str: str, end_date_str: str) -> float:
    """
    Calculates total WFH days excluding Mondays (0) and Fridays (4)
    as they are default WFH days.
    """
    start = datetime.strptime(start_date_str, VISUAL_DATE_FORMAT).date()
    end = datetime.strptime(end_date_str, VISUAL_DATE_FORMAT).date()

    total_days = 0.0
    current = start
    while current <= end:
        # 0 = Monday, 4 = Friday
        if current.weekday() not in [0, 4]:
            total_days += 1.0
        current += timedelta(days=1)

    return total_days
