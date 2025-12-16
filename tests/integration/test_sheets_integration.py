import logging

import pytest

from app.core import settings
from app.services.sheets_service import SheetsService

# Configure logging to see output
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants for test user
TEST_USER_NAME = "Phuong Tan Thanh"
TEST_SLACK_ID = "U0944QQVD9B"

# Skip all tests in this module if credentials are missing
pytestmark = pytest.mark.skipif(
    not settings.GOOGLE_SHEETS_CREDENTIALS_JSON or not settings.GOOGLE_SHEET_ID,
    reason="Google Sheets credentials not set in environment.",
)


def test_real_cross_month_sync():
    """
    Tests actual sync to Google Sheets for a cross-month request.
    WARNING: This writes to the PRODUCTION sheet.
    """
    # Define a cross-month request
    # Late Dec 2025 to Early Jan 2026
    start_date_str = "2025-12-29"
    end_date_str = "2026-01-02"

    request_data = {
        "id": "integration-test-001",
        "created_by": TEST_SLACK_ID,
        "start_date": start_date_str,
        "end_date": end_date_str,
        "type": "leave",
        "meta_data": {
            "leave_type": "full_day",
            "reason": "Integration Test - Please Ignore/Delete",
        },
    }

    logger.info(
        f"Starting Integration Test: Syncing request for {TEST_USER_NAME} ({TEST_SLACK_ID})"
    )

    # 1. Sync Request
    SheetsService.sync_request(request_data)

    logger.info("Sync completed.")


def test_real_cleanup():
    """
    Helper to clean up the test entry.
    """
    start_date_str = "2025-12-29"
    end_date_str = "2026-01-02"

    request_data = {
        "id": "integration-test-001",
        "created_by": TEST_SLACK_ID,
        "start_date": start_date_str,
        "end_date": end_date_str,
    }

    logger.info("Cleaning up Integration Test entry...")
    SheetsService.delete_request(request_data)
    logger.info("Cleanup completed.")
