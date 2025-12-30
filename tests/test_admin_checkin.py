from unittest.mock import patch

import pytest

from app.api.admin import analyze_checkin_db


# Mock DynamoDBService
@pytest.fixture
def mock_db_service():
    with patch("app.api.admin.db") as mock_db:
        # Defaults
        mock_db.get_monthly_config.return_value = {"holidays": [], "cutoff_date": None}
        mock_db.get_all_users.return_value = [
            {"full_name": "John Doe", "slack_id": "U123", "is_active": True},
            {"full_name": "Jane Smith", "slack_id": "U456", "is_active": True},
        ]
        mock_db.get_checkins.return_value = []
        mock_db.get_approved_requests.return_value = []
        yield mock_db


@pytest.mark.asyncio
async def test_analyze_checkin_discrepancy(mock_db_service):
    # Setup: John Doe has no check-ins and no requests -> Discrepancy (Missing Check-in)
    # We need a target date like "2023-12-05" (Tuesday)

    mock_db_service.get_checkins.return_value = []  # No checkins

    # We call analyze for 2023-12
    # It checks Tue/Wed/Thu. 2023-12-05 is Tue.

    result = await analyze_checkin_db("2023-12")

    # Check discrepancies
    discrepancies = result["discrepancies"]
    # John Doe should be in discrepancies
    john_discrepancy = next((d for d in discrepancies if d["name"] == "John Doe"), None)
    assert john_discrepancy is not None
    assert john_discrepancy["status"] == "Missing Check-in"


@pytest.mark.asyncio
async def test_analyze_checkin_approved_leave(mock_db_service):
    # Setup: John Doe has approved leave on the target date "2023-12-05"
    mock_db_service.get_approved_requests.return_value = [
        {
            "id": "req-1",
            "type": "leave",
            "start_date": "2023-12-05",
            "end_date": "2023-12-05",
            "total_days": 1.0,
        }
    ]

    result = await analyze_checkin_db("2023-12")

    # Check discrepancies
    discrepancies = result["discrepancies"]
    # John Doe should NOT be in discrepancies for 2023-12-05
    john_discrepancy = next(
        (
            d
            for d in discrepancies
            if d["name"] == "John Doe" and d["date"] == "2023-12-05"
        ),
        None,
    )
    assert john_discrepancy is None
