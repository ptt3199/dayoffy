import json
from datetime import datetime, timedelta


def create_slack_payload(view_state_values, private_metadata, user_id="U123456"):
    """Helper to create a minimal valid Slack view_submission payload"""
    return {
        "type": "view_submission",
        "team": {"id": "T123456", "domain": "test-team"},
        "user": {"id": user_id, "username": "testuser", "name": "Test User"},
        "view": {
            "id": "V123456",
            "type": "modal",
            "callback_id": "request_submission",
            "private_metadata": private_metadata,
            "state": {"values": view_state_values},
            "app_id": "A123456",
            "external_id": "",
            "bot_id": "B123456",
        },
        "api_app_id": "A123456",
        "token": "verification-token",  # Deprecated but included
    }


def test_modal_submission_valid(
    client, mock_dynamodb, mock_slack, mock_sheets, mock_signature_verifier
):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    next_week = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")

    # Mock return values
    mock_dynamodb.check_overlap.return_value = False
    mock_dynamodb.get_next_ref_id.return_value = "REQ-001"
    mock_dynamodb.get_user_history.return_value = []

    mock_slack.send_dm.return_value = ("12345.6789", "D123456")  # ts, channel
    mock_slack.post_to_channel.return_value = ("12345.6789", "C123456")

    payload = create_slack_payload(
        view_state_values={
            "start_date_block": {"start_date": {"selected_date": tomorrow}},
            "end_date_block": {"end_date": {"selected_date": next_week}},
            "reason_block": {"reason_input": {"value": "Vacation"}},
        },
        private_metadata="leave|full_day|morning",
    )

    # We need to wrap payload in 'payload' form field or JSON depending on how Bolt expects it
    # Bolt "view_submission" comes as a form-encoded 'payload' parameter OR raw body JSON?
    # Usually interactivity is x-www-form-urlencoded with payload={json}

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={
            "x-slack-request-timestamp": str(int(datetime.now().timestamp())),
            "x-slack-signature": "v0=mock-signature",
        },
    )

    assert response.status_code == 200
    # Bolt returns empty 200 for successful ack()
    assert response.text == ""

    # Verify DB call
    mock_dynamodb.create_request.assert_called_once()
    args, _ = mock_dynamodb.create_request.call_args
    req = args[0]
    assert req.start_date == tomorrow
    assert req.end_date == next_week
    assert req.type == "leave"

    # Verify Sheets Sync
    # Bolt may process handlers asynchronously, so we poll for the call
    import time

    for _ in range(20):
        if mock_sheets.sync_request.call_count >= 1:
            break
        time.sleep(0.1)

    mock_sheets.sync_request.assert_called_once()


def test_modal_submission_past_date(client, mock_dynamodb, mock_signature_verifier):
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    payload = create_slack_payload(
        view_state_values={
            "start_date_block": {"start_date": {"selected_date": yesterday}},
            "end_date_block": {"end_date": {"selected_date": yesterday}},
            "reason_block": {"reason_input": {"value": "Late request"}},
        },
        private_metadata="leave|full_day|morning",
    )

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={
            "x-slack-request-timestamp": str(int(datetime.now().timestamp())),
            "x-slack-signature": "v0=mock-signature",
        },
    )

    assert response.status_code == 200
    data = response.json()

    # Expect Slack protocol error response
    assert "response_action" in data
    assert data["response_action"] == "errors"
    assert "start_date_block" in data["errors"]
    assert data["errors"]["start_date_block"] == "Date cannot be in the past."

    # Ensure DB was NOT called
    mock_dynamodb.create_request.assert_not_called()


def test_modal_submission_end_before_start(
    client, mock_dynamodb, mock_signature_verifier
):
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    today = datetime.now().strftime("%Y-%m-%d")  # Assuming today is before tomorrow

    payload = create_slack_payload(
        view_state_values={
            "start_date_block": {"start_date": {"selected_date": tomorrow}},
            "end_date_block": {"end_date": {"selected_date": today}},  # Invalid
            "reason_block": {"reason_input": {"value": "Time travel"}},
        },
        private_metadata="leave|full_day|morning",
    )

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={
            "x-slack-request-timestamp": str(int(datetime.now().timestamp())),
            "x-slack-signature": "v0=mock-signature",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["response_action"] == "errors"
    assert "end_date_block" in data["errors"]
    assert data["errors"]["end_date_block"] == "End date must be after start date."


def create_slack_action_payload(
    action_id, value, state_values=None, user_id="U_MANAGER"
):
    """Helper to create a minimal valid Slack block_actions payload"""
    return {
        "type": "block_actions",
        "team": {"id": "T123456", "domain": "test-team"},
        "user": {"id": user_id, "username": "manager", "name": "Manager User"},
        "api_app_id": "A123456",
        "token": "verification-token",
        "container": {
            "type": "message",
            "message_ts": "123.456",
            "channel_id": "C_MGR",
        },
        "trigger_id": "trigger_123",
        "actions": [
            {
                "action_id": action_id,
                "block_id": "action_block_id",
                "text": {"type": "plain_text", "text": "Approve", "emoji": True},
                "value": value,
                "type": "button",
                "action_ts": "123.456",
            }
        ],
        "state": {"values": state_values or {}},
    }


def test_manager_approval_with_note(
    client, mock_dynamodb, mock_slack, mock_sheets, mock_signature_verifier
):
    req_id = "req-123"
    note = "Looks good!"

    # Mock DB interactions
    mock_dynamodb.get_request.return_value = {
        "id": req_id,
        "status": "pending",
        "created_by": "U_EMPLOYEE",
        "message_refs": {"employee_dm": {"ts": "111.111", "channel": "D_EMP"}},
        "type": "leave",
        "start_date": "2023-01-01",
        "end_date": "2023-01-02",
        "reason": "Vacation",
    }
    mock_dynamodb.get_user_history.return_value = []

    # Mock Slack API return values
    mock_slack.post_to_channel.return_value = ("12345.6789", "C_CHANNEL")

    # Construct payload with note in state
    state_values = {
        "manager_note_block": {
            "manager_note": {"type": "plain_text_input", "value": note}
        }
    }
    payload = create_slack_action_payload("approve_request", req_id, state_values)

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={
            "x-slack-request-timestamp": str(int(datetime.now().timestamp())),
            "x-slack-signature": "v0=mock-signature",
        },
    )

    assert response.status_code == 200
    assert response.text == ""

    # Verify DB update call with note
    mock_dynamodb.update_status.assert_called_with(
        req_id, "approved", manager_note=note
    )

    # Verify Slack update message to Employee includes note
    # call_args_list items are (args, kwargs)
    # We look for the call updating employee DM
    found_employee_update = False
    for call in mock_slack.update_message.call_args_list:
        args, kwargs = call
        if args[1] == "111.111":  # ts matches employee ref
            found_employee_update = True
            blocks = kwargs.get("blocks", [])
            # Convert blocks to string to check for note presence easily
            blocks_str = str(blocks)
            assert note in blocks_str, (
                "Manager note not found in employee notification blocks"
            )
            assert "Approved" in blocks_str

    assert found_employee_update, "Employee DM was not updated"


def test_cancel_past_request_fails(
    client, mock_dynamodb, mock_slack, mock_sheets, mock_signature_verifier
):
    req_id = "req-past"

    # Mock DB: Request ended in the past
    past_date = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")

    mock_dynamodb.get_request.return_value = {
        "id": req_id,
        "status": "approved",
        "created_by": "U_EMPLOYEE",
        "end_date": past_date,
        # ... other fields if needed by get_request or subsequent logic
    }

    payload = create_slack_action_payload("cancel_request", req_id)

    response = client.post(
        "/slack/events",
        data={"payload": json.dumps(payload)},
        headers={
            "x-slack-request-timestamp": str(int(datetime.now().timestamp())),
            "x-slack-signature": "v0=mock-signature",
        },
    )

    assert response.status_code == 200

    # Verify post_ephemeral was called
    mock_slack.post_ephemeral.assert_called_once()
    args, kwargs = mock_slack.post_ephemeral.call_args
    assert "cannot cancel a request that has already passed" in args[2]

    # Verify DB status was NOT updated to cancelled
    mock_dynamodb.update_status.assert_not_called()
