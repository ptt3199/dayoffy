from unittest.mock import MagicMock, patch

import pytest

from app.handlers.actions import process_action
from app.handlers.views import handle_submission


@pytest.fixture
def mock_sheets_service():
    with patch("app.handlers.actions.SheetsService") as mock_sheets_actions:
        yield mock_sheets_actions


@pytest.fixture
def mock_dynamodb_service():
    # Patch where it is used, not where it is defined
    with (
        patch("app.handlers.views.DynamoDBService") as mock_db_views,
        patch("app.handlers.actions.DynamoDBService") as mock_db_actions,
    ):
        # Create a single mock instance to be used by both
        mock_instance = MagicMock()
        mock_instance.get_next_ref_id.return_value = "OFF-TEST"
        mock_instance.check_overlap.return_value = False
        mock_instance.get_user_history.return_value = []

        # For actions.py: get_request
        mock_request = {
            "id": "req-123",
            "status": "pending",
            "created_by": "U123",
            "message_refs": {},
            "end_date": "2025-12-25",  # Future date
        }
        mock_instance.get_request.return_value = mock_request

        # Assign the same mock instance to both patches
        mock_db_views.return_value = mock_instance
        mock_db_actions.return_value = mock_instance

        yield mock_instance


@pytest.fixture
def mock_slack_service():
    with (
        patch("app.handlers.views.SlackService") as mock_slack_views,
        patch("app.handlers.actions.SlackService") as mock_slack_actions,
    ):
        mock_instance = MagicMock()
        mock_instance.send_dm.return_value = ("ts1", "ch1")
        mock_instance.post_to_channel.return_value = ("ts2", "ch2")

        mock_slack_views.return_value = mock_instance
        mock_slack_actions.return_value = mock_instance

        yield mock_instance


@pytest.fixture
def mock_block_builder():
    with (
        patch("app.handlers.views.BlockBuilder") as mock_bb_views,
        patch("app.handlers.actions.BlockBuilder") as mock_bb_actions,
    ):
        # Configure methods to return JSON-serializable mocks (dicts)
        mock_bb_views.public_announcement.return_value = [
            {"type": "section", "text": {"type": "mrkdwn", "text": "public"}}
        ]
        mock_bb_views.employee_confirmation.return_value = [
            {"type": "section", "text": {"type": "mrkdwn", "text": "employee"}}
        ]
        mock_bb_views.manager_approval.return_value = [
            {"type": "section", "text": {"type": "mrkdwn", "text": "manager"}}
        ]

        # Share configuration
        mock_bb_actions.public_announcement.return_value = (
            mock_bb_views.public_announcement.return_value
        )
        mock_bb_actions.employee_confirmation.return_value = (
            mock_bb_views.employee_confirmation.return_value
        )
        mock_bb_actions.manager_approval.return_value = (
            mock_bb_views.manager_approval.return_value
        )

        yield mock_bb_views  # Yield one, they are separate mocks but configured identically


def test_sync_logic_flow(
    mock_sheets_service, mock_dynamodb_service, mock_slack_service, mock_block_builder
):
    """
    Test that handle_submission (creation) does NOT call sync_request,
    but process_action (approval) DOES call sync_request.
    """

    # --- Step 1: Create Request ---
    ack = MagicMock()
    body = {"user": {"id": "U123"}}
    client = MagicMock()
    logger = MagicMock()

    # Mock view payload with future dates
    view = {
        "state": {
            "values": {
                "start_date_block": {"start_date": {"selected_date": "2026-12-25"}},
                "end_date_block": {"end_date": {"selected_date": "2026-12-26"}},
                "reason_block": {"reason_input": {"value": "Test Sync"}},
            }
        },
        "private_metadata": "leave|full_day|morning",
    }

    # Call handle_submission
    handle_submission(ack, body, client, view, logger)

    # Verify DB creation happened
    assert mock_dynamodb_service.create_request.called

    # Verify Sheets Sync was NOT called (CRITICAL CHECK)
    assert not mock_sheets_service.sync_request.called, (
        "SheetsService.sync_request should NOT be called on creation"
    )

    # --- Step 2: Approve Request ---

    # Call process_action with "approved"
    process_action("req-123", "approved")

    # Verify DB update happened
    assert mock_dynamodb_service.update_status.called

    # Verify Sheets Sync WAS called (CRITICAL CHECK)
    assert mock_sheets_service.sync_request.called, (
        "SheetsService.sync_request MUST be called on approval"
    )
