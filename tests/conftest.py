import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

# Mock settings BEFORE importing app
os.environ["SLACK_BOT_TOKEN"] = "xoxb-test-token"
os.environ["SLACK_SIGNING_SECRET"] = "test-signing-secret"
os.environ["SLACK_COMMAND"] = "/dayoff"
os.environ["ENVIRONMENT"] = "test"  # Skip database connection check
os.environ["SKIP_DB_CONNECTION_CHECK"] = "true"  # Explicitly skip DB check


# Patch WebClient.auth_test to succeed during App init
# We need to do this before importing app.main because App is instantiated at import time
class MockSlackResponse(dict):
    @property
    def headers(self2):
        return {}


with patch(
    "slack_sdk.WebClient.auth_test",
    return_value=MockSlackResponse(
        {"ok": True, "user_id": "U123456", "bot_id": "B123456"}
    ),
):
    from app.main import api


@pytest.fixture
def client():
    # Disable signature verification for tests
    # We patch the request handler or middlewares if possible
    # But simpler is to patch the SlackRequestHandler.handle method?
    # Actually, we want to test the full stack but without signature validation failure.
    # Slack Bolt's RequestVerification can be disabled?

    # For integration tests against the raw endpoint, we usually need to generate a valid signature
    # OR patch the signature verifier.
    with TestClient(api) as c:
        yield c


@pytest.fixture
def mock_dynamodb():
    with (
        patch("app.handlers.views.DynamoDBService") as mock_view,
        patch("app.handlers.actions.DynamoDBService") as mock_action,
    ):
        # Ensure both handlers get the same mock instance
        mock_instance = mock_view.return_value
        mock_action.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_slack():
    with (
        patch("app.handlers.views.SlackService") as mock_view,
        patch("app.handlers.actions.SlackService") as mock_action,
    ):
        mock_instance = mock_view.return_value
        mock_action.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_sheets():
    # Patch actions (top-level import) and service source (for views local import)
    # Use a single mock object for both
    from unittest.mock import MagicMock

    shared_mock = MagicMock()
    with (
        patch("app.handlers.actions.SheetsService", new=shared_mock),
        patch("app.services.sheets_service.SheetsService", new=shared_mock),
    ):
        yield shared_mock


@pytest.fixture
def mock_signature_verifier():
    # Patch the underlying SignatureVerifier used by Bolt
    with patch("slack_sdk.signature.SignatureVerifier.is_valid", return_value=True):
        yield
