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


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_custom_2_hours(mock_get_ss):
    """Test syncing a request for custom 2 hours (09:00 - 11:00).
    Should write -2 to the sheet, not -8."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Alice", "UC-01", "U123456"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 5
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns (Row 2)
    mock_target_sheet.row_values.return_value = [
        "User",
        "",
        "",
        "",
        "2023-12-25",
    ]

    # Request Data with custom 2 hours (09:00 - 11:00)
    req_data = {
        "id": "req-custom-2h",
        "created_by": "U123456",
        "start_date": "2023-12-25",
        "end_date": "2023-12-25",
        "type": "leave",
        "meta_data": {
            "leave_type": "custom",
            "times": {"start": "09:00", "end": "11:00"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -2, not -8
    mock_target_sheet.update_cell.assert_called_with(5, 5, -2.0)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_morning_half_day(mock_get_ss):
    """Test syncing a morning half-day request.
    Should write -4 to the sheet."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Bob", "UC-02", "U999999"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 6
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "",
        "",
        "2023-12-26",
    ]

    # Request Data for morning (08:00 - 12:00)
    req_data = {
        "id": "req-morning",
        "created_by": "U999999",
        "start_date": "2023-12-26",
        "end_date": "2023-12-26",
        "type": "leave",
        "meta_data": {
            "leave_type": "morning",
            "times": {"start": "08:00", "end": "12:00"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -4.0
    mock_target_sheet.update_cell.assert_called_with(6, 4, -4.0)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_afternoon_half_day(mock_get_ss):
    """Test syncing an afternoon half-day request.
    Should write -4 to the sheet."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Charlie", "UC-03", "U888888"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 7
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "",
        "2023-12-27",
    ]

    # Request Data for afternoon (13:00 - 17:00)
    req_data = {
        "id": "req-afternoon",
        "created_by": "U888888",
        "start_date": "2023-12-27",
        "end_date": "2023-12-27",
        "type": "leave",
        "meta_data": {
            "leave_type": "afternoon",
            "times": {"start": "13:00", "end": "17:00"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -4.0
    mock_target_sheet.update_cell.assert_called_with(7, 3, -4.0)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_custom_3_5_hours(mock_get_ss):
    """Test syncing a custom 3.5 hours request (09:00 - 12:30).
    Should write -3.5 to the sheet."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["David", "UC-04", "U777777"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 8
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "2023-12-28",
    ]

    # Request Data for custom 3.5 hours (09:00 - 12:30)
    req_data = {
        "id": "req-custom-3.5h",
        "created_by": "U777777",
        "start_date": "2023-12-28",
        "end_date": "2023-12-28",
        "type": "leave",
        "meta_data": {
            "leave_type": "custom",
            "times": {"start": "09:00", "end": "12:30"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -3.5
    mock_target_sheet.update_cell.assert_called_with(8, 2, -3.5)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_legacy_morning_without_times(mock_get_ss):
    """Test syncing a legacy morning half-day request without times field.
    Should write -4 to the sheet (fallback behavior)."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Eve", "UC-05", "U666666"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 9
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "ID",
        "2023-12-29",
    ]

    # Legacy Request Data: morning without times field
    req_data = {
        "id": "req-legacy-morning",
        "created_by": "U666666",
        "start_date": "2023-12-29",
        "end_date": "2023-12-29",
        "type": "leave",
        "meta_data": {
            "leave_type": "morning",
            # No times field - legacy data
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -4 (fallback for legacy data)
    mock_target_sheet.update_cell.assert_called_with(9, 3, -4)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_legacy_afternoon_without_times(mock_get_ss):
    """Test syncing a legacy afternoon half-day request without times field.
    Should write -4 to the sheet (fallback behavior)."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Frank", "UC-06", "U555555"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 10
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "2023-12-28",  # Thursday, not a weekend
    ]

    # Legacy Request Data: afternoon without times field
    req_data = {
        "id": "req-legacy-afternoon",
        "created_by": "U555555",
        "start_date": "2023-12-28",
        "end_date": "2023-12-28",
        "type": "leave",
        "meta_data": {
            "leave_type": "afternoon",
            # No times field - legacy data
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should update cell with -4 (fallback for legacy data)
    mock_target_sheet.update_cell.assert_called_with(10, 2, -4)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_zero_duration_custom(mock_get_ss):
    """Test syncing a request with zero duration (same start/end time).
    Should fall back to -8 (full day default) and log a warning."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["George", "UC-07", "U444444"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 11
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "ID",
        "2024-01-15",
    ]

    # Request Data with zero duration (09:00 - 09:00)
    req_data = {
        "id": "req-zero-duration",
        "created_by": "U444444",
        "start_date": "2024-01-15",
        "end_date": "2024-01-15",
        "type": "leave",
        "meta_data": {
            "leave_type": "custom",
            "times": {"start": "09:00", "end": "09:00"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should fall back to -8 (full day default)
    mock_target_sheet.update_cell.assert_called_with(11, 3, -8)


@patch("app.services.sheets_service.SheetsService.get_spreadsheet")
def test_sync_request_zero_duration_morning(mock_get_ss):
    """Test syncing a morning request with zero duration.
    Should fall back to -4 (morning half-day)."""
    # Mock Spreadsheet and Worksheets
    mock_ss = MagicMock()
    mock_map_sheet = MagicMock()
    mock_target_sheet = MagicMock()
    mock_get_ss.return_value = mock_ss

    # Mock sheets lookup
    def get_sheet_side_effect(name):
        if name == "Define category":
            return mock_map_sheet
        return mock_target_sheet

    mock_ss.worksheet.side_effect = get_sheet_side_effect

    # Mock user mapping
    mock_map_sheet.get_values.return_value = [
        ["Helen", "UC-08", "U333333"],
    ]

    # Mock find user
    mock_cell = MagicMock()
    mock_cell.row = 12
    mock_target_sheet.find.return_value = mock_cell

    # Mock date columns
    mock_target_sheet.row_values.return_value = [
        "User",
        "2024-01-16",
    ]

    # Request Data with zero duration but morning type
    req_data = {
        "id": "req-zero-morning",
        "created_by": "U333333",
        "start_date": "2024-01-16",
        "end_date": "2024-01-16",
        "type": "leave",
        "meta_data": {
            "leave_type": "morning",
            "times": {"start": "08:00", "end": "08:00"},
        },
    }

    # Run Sync
    SheetsService.sync_request(req_data)

    # Verify: should fall back to -4 (morning half-day)
    mock_target_sheet.update_cell.assert_called_with(12, 2, -4)
