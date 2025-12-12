# DayOffy Test Suite

This directory contains the automated and manual testing resources for the DayOffy application.

## Directory Structure

Testing is split into two main categories:

-   **`unit/`**: Isolated tests for individual components (Services, UI Blocks, Core Validators). These tests run fast and mock external dependencies (AWS, Google Sheets, Slack).
    -   `core/`: Tests for validators and utility functions.
    -   `services/`: Tests for business logic services (e.g., `SheetsService`).
    -   `ui/`: Tests for Slack Block Kit UI generation.
-   **`integration/`**: Tests that verify the interaction between components or with external systems.
    -   `test_api_integration.py`: Verifies Slack Event flow and Database/Service interactions (using mocks where appropriate).
    -   `test_sheets_integration.py`: **Real integration tests** that write to the actual Google Sheets. Requires valid credentials.

## Running Tests

We use `pytest` as the test runner.

### Run All Tests

```bash
uv run pytest
```

### Run Unit Tests Only

```bash
uv run pytest tests/unit
```

### Run Integration Tests Only

```bash
uv run pytest tests/integration
```

> **Note**: `test_sheets_integration.py` will automatically skip if `GOOGLE_SHEETS_CREDENTIALS_JSON` or `GOOGLE_SHEET_ID` are not present in your environment variables.

### Viewing Output/Logs

Pytest captures stdout/stderr by default. To see logs (e.g., for debugging or checking integration test progress), use the `-s` flag:

```bash
uv run pytest -s
```

## Manual Testing

For scenarios that require manual verification in the Slack UI, please refer to [manual_test_scenarios.md](manual_test_scenarios.md).
