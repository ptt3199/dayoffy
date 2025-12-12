from unittest.mock import MagicMock, patch

import pytest

from app.core import settings
from app.services.sheets_service import SheetsService


@pytest.fixture(autouse=True)
def reset_singleton():
    """Reset SheetsService singleton state before each test."""
    SheetsService._client = None
    SheetsService._spreadsheet = None
    yield
    SheetsService._client = None
    SheetsService._spreadsheet = None


@patch("app.services.sheets_service.Credentials")
@patch("app.services.sheets_service.gspread")
def test_get_client_json_success(mock_gspread, mock_creds):
    # Setup settings
    with patch.object(
        settings, "GOOGLE_SHEETS_CREDENTIALS_JSON", '{"type": "service_account"}'
    ):
        # Setup mocks
        mock_creds.from_service_account_info.return_value = MagicMock()
        mock_gspread.authorize.return_value = MagicMock()

        client = SheetsService.get_client()

        assert client is not None
        mock_creds.from_service_account_info.assert_called_once()
        mock_gspread.authorize.assert_called_once()


def test_get_client_no_creds():
    with patch.object(settings, "GOOGLE_SHEETS_CREDENTIALS_JSON", None):
        client = SheetsService.get_client()
        assert client is None


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_success(mock_get_ss):
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock: 1. User Mapping
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Return [Name, Code, SlackID] in cols H:J
    # The logic iterates looking for row[2] == slack_id
    mock_map_sheet.get_values.return_value = [
        ["Alice", "UC-01", "U123456"],
        ["Bob", "UC-02", "U999999"],
    ]

    # Mock: 3. Find User Row (Bob)
    mock_cell = MagicMock()
    mock_cell.row = 5
    # find returns a cell
    mock_target_sheet.find.return_value = mock_cell

    # Mock: 4. Find Date Columns (Row 2)
    # Simulate header with dates: Col 1=User... Col 5=2023-12-25
    # index 0="User", 1="", 2="", 3="", 4="2023-12-25" -> Col 5
    mock_target_sheet.row_values.return_value = [
        "User",
        "",
        "",
        "",
        "2023-12-25",
        "2023-12-26",
    ]

    # Request Data
    req_data = {
        "id": "req-1",
        "created_by": "U999999",  # Bob
        "start_date": "2023-12-25",
        "end_date": "2023-12-25",  # One day
        "type": "leave",
        "meta_data": {"leave_type": "full_day"},
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verifications
    # 1. User name lookup
    mock_map_sheet.get_values.assert_called_with("H:J")

    # 3. Find User
    mock_target_sheet.find.assert_called_with("Bob", in_column=4)

    # 4. Update
    # Date "2023-12-25" is at index 4 in row_values list -> Col 5 (1-based)
    # Expected value for full_day leave is -8
    # Verify it was called efficiently
    mock_target_sheet.update_cell.assert_called_with(5, 5, -8)


@patch("app.services.sheets_service.gspread")
@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_wfh(mock_get_ss, mock_gspread):
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock utils returns A1 string
    mock_gspread.utils.rowcol_to_a1.return_value = "A10"

    mock_ss.worksheet.side_effect = (
        lambda name: mock_map_sheet if name == "Define category" else mock_target_sheet
    )
    mock_map_sheet.get_values.return_value = [["Alice", "UC-01", "U123456"]]

    mock_cell = MagicMock()
    mock_cell.row = 10
    mock_target_sheet.find.return_value = mock_cell

    # Date 2023-12-25 is index 0 -> Col 1
    mock_target_sheet.row_values.return_value = ["2023-12-25"]

    req_data = {
        "id": "req-2",
        "created_by": "U123456",
        "start_date": "2023-12-25",
        "end_date": "2023-12-25",
        "type": "wfh",
    }

    SheetsService.sync_request(req_data)

    # Verify WFH formatting
    mock_gspread.utils.rowcol_to_a1.assert_called_with(10, 1)
    mock_target_sheet.format.assert_called()
    args, kwargs = mock_target_sheet.format.call_args
    assert args[0] == "A10"
    expected_fmt = {
        "backgroundColor": {
            "red": 56 / 255.0,
            "green": 118 / 255.0,
            "blue": 29 / 255.0,
        }
    }
    assert args[1] == expected_fmt


def test_calculate_duration():
    duration = SheetsService._calculate_duration("09:00", "13:30")
    assert duration == 4.5

    duration = SheetsService._calculate_duration("09:00", "09:00")
    assert duration == 0

    duration = SheetsService._calculate_duration(None, "09:00")
    assert duration == 0


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
@patch("app.services.sheets_service.SheetsService._get_user_name")
def test_sync_request_cross_month(mock_get_user_name, mock_get_spreadsheet):
    """
    Test syncing a request that spans across two months (e.g., Dec to Jan).
    Ensures that dates are written to the correct monthly sheets.
    """
    # Setup Mocks
    mock_ss = MagicMock()
    mock_get_spreadsheet.return_value = mock_ss
    mock_get_user_name.return_value = "Test User"

    # Mock Sheets
    sheet_dec = MagicMock()
    sheet_dec.title = "Forecast December 2025"
    sheet_jan = MagicMock()
    sheet_jan.title = "Forecast January 2026"

    # When looking up sheets
    def get_worksheet_side_effect(title):
        if title == "Forecast December 2025":
            return sheet_dec
        elif title == "Forecast January 2026":
            return sheet_jan
        raise Exception("Sheet not found")

    mock_ss.worksheet.side_effect = get_worksheet_side_effect

    # Mock User Row Finding
    mock_cell = MagicMock()
    mock_cell.row = 10
    sheet_dec.find.return_value = mock_cell
    sheet_jan.find.return_value = mock_cell

    # Mock Date Columns
    # Dec: 2025-12-29 to 2025-12-31
    sheet_dec.row_values.return_value = [
        "User",
        "ID",
        "",
        "2025-12-29",
        "2025-12-30",
        "2025-12-31",
    ]
    # Jan: 2026-01-01 to 2026-01-02
    sheet_jan.row_values.return_value = ["User", "ID", "", "2026-01-01", "2026-01-02"]

    # Request crossing months
    request_data = {
        "id": "req-123",
        "created_by": "U12345",
        "start_date": "2025-12-29",
        "end_date": "2026-01-02",
        "type": "leave",
        "meta_data": {"leave_type": "full_day"},
    }

    # Execute
    SheetsService.sync_request(request_data)

    # Verification
    # Should have called update_cell on sheet_dec for Dec dates (3 days)
    # AND on sheet_jan for Jan dates (2 days).

    # Dec dates: cols 4, 5, 6
    assert sheet_dec.update_cell.call_count == 3

    # Jan dates: cols 4, 5
    assert sheet_jan.update_cell.call_count == 2
    assert sheet_jan.update_cell.called is True
