from datetime import datetime, timedelta

import gspread
import pytest

from app.services.sheets_service import SheetsService

# Constants
TEST_USER_NAME = "Phuong Tan Thanh"  # MUST MATCH A USER IN YOUR "Define category" SHEET
TEST_SLACK_ID = "U0944QQVD9B"  # MUST MATCH THE USER ABOVE
USER_START_DATE = datetime(2025, 12, 15)


@pytest.fixture(scope="module")
def sheet_context():
    """
    Fixture to setup the sheet connection and find the user row once for all tests.
    Returns a dict with 'sheet', 'user_row', 'base_date'.
    """
    client = SheetsService.get_client()
    if not client:
        pytest.skip("Skipping Sheets integration tests: No credentials found.")

    ss = SheetsService.get_spreadsheet()
    if not ss:
        pytest.skip("Failed to get spreadsheet (ID might be missing). Skipping.")

    # Find Sheet
    sheet_name = USER_START_DATE.strftime("Forecast %B %Y")
    try:
        sheet = ss.worksheet(sheet_name)
    except Exception:
        pytest.fail(f"Sheet '{sheet_name}' not found. Please create it for testing.")

    # Find User Row
    try:
        cell = sheet.find(TEST_USER_NAME, in_column=4)
        user_row = cell.row
    except Exception:
        pytest.fail(f"User '{TEST_USER_NAME}' not found in Column D.")

    return {"sheet": sheet, "user_row": user_row, "base_date": USER_START_DATE}


def find_date_col(sheet, date_obj):
    row_values = sheet.row_values(2)

    target_str_1 = date_obj.strftime("%Y-%m-%d")
    target_str_2 = date_obj.strftime("%Y/%m/%d")
    target_str_3 = f"{date_obj.day}-{date_obj.strftime('%b')}"

    base = datetime(1899, 12, 30)

    for idx, val in enumerate(row_values):
        s_val = str(val).strip()
        if s_val == target_str_1 or s_val == target_str_2 or s_val == target_str_3:
            return idx + 1

        try:
            serial = float(val)
            d = (base + timedelta(days=serial)).date()
            if d == date_obj.date():
                return idx + 1
        except Exception:
            pass

    raise ValueError(
        f"Date {date_obj.date()} ({target_str_3}) not found in header row."
    )


def get_cell_color(sheet, row, col):
    a1 = gspread.utils.rowcol_to_a1(row, col)
    fields = "sheets(data(rowData(values(userEnteredFormat(backgroundColor)))))"
    try:
        res = sheet.spreadsheet.client.request(
            "get",
            f"https://sheets.googleapis.com/v4/spreadsheets/{sheet.spreadsheet.id}",
            params={"ranges": f"'{sheet.title}'!{a1}", "fields": fields},
        )
        data = res.json()
        try:
            return data["sheets"][0]["data"][0]["rowData"][0]["values"][0][
                "userEnteredFormat"
            ]["backgroundColor"]
        except (KeyError, IndexError):
            return None
    except Exception as e:
        print(f"Error fetching color: {e}")
        return None


def clear_test_slot(sheet, row, col):
    sheet.update_cell(row, col, "")
    sheet.format(gspread.utils.rowcol_to_a1(row, col), {"backgroundColor": None})


def test_leave_full_day(sheet_context):
    sheet = sheet_context["sheet"]
    row = sheet_context["user_row"]
    date_obj = sheet_context["base_date"]

    col = find_date_col(sheet, date_obj)

    # Setup
    clear_test_slot(sheet, row, col)

    req = {
        "id": "test-req-1",
        "created_by": TEST_SLACK_ID,
        "start_date": date_obj.strftime("%Y-%m-%d"),
        "end_date": date_obj.strftime("%Y-%m-%d"),
        "type": "leave",
        "meta_data": {"leave_type": "full_day"},
    }

    # Action
    SheetsService.sync_request(req)

    # Verify
    val = sheet.cell(row, col).value
    assert float(val) == -8.0, f"Expected -8, got {val}"

    color = get_cell_color(sheet, row, col)
    # Check for white/none
    is_white = (not color) or (color.get("red") == 1 and color.get("green") == 1)
    assert is_white, f"Expected no color, got {color}"


def test_leave_half_day(sheet_context):
    sheet = sheet_context["sheet"]
    row = sheet_context["user_row"]
    date_obj = sheet_context["base_date"] + timedelta(days=1)

    col = find_date_col(sheet, date_obj)

    clear_test_slot(sheet, row, col)

    req = {
        "id": "test-req-2",
        "created_by": TEST_SLACK_ID,
        "start_date": date_obj.strftime("%Y-%m-%d"),
        "end_date": date_obj.strftime("%Y-%m-%d"),
        "type": "leave",
        "meta_data": {"leave_type": "morning"},
    }

    SheetsService.sync_request(req)

    val = sheet.cell(row, col).value
    assert float(val) == -4.0, f"Expected -4, got {val}"


def test_leave_hours(sheet_context):
    sheet = sheet_context["sheet"]
    row = sheet_context["user_row"]
    date_obj = sheet_context["base_date"] + timedelta(days=2)

    col = find_date_col(sheet, date_obj)

    clear_test_slot(sheet, row, col)

    req = {
        "id": "test-req-3",
        "created_by": TEST_SLACK_ID,
        "start_date": date_obj.strftime("%Y-%m-%d"),
        "end_date": date_obj.strftime("%Y-%m-%d"),
        "type": "leave",
        "meta_data": {
            "leave_type": "hours",
            "times": {"start": "08:00", "end": "10:30"},
        },
    }

    SheetsService.sync_request(req)

    val = sheet.cell(row, col).value
    assert float(val) == -2.5, f"Expected -2.5, got {val}"


def test_wfh(sheet_context):
    sheet = sheet_context["sheet"]
    row = sheet_context["user_row"]
    date_obj = sheet_context["base_date"] + timedelta(days=3)

    col = find_date_col(sheet, date_obj)

    clear_test_slot(sheet, row, col)

    req = {
        "id": "test-req-4",
        "created_by": TEST_SLACK_ID,
        "start_date": date_obj.strftime("%Y-%m-%d"),
        "end_date": date_obj.strftime("%Y-%m-%d"),
        "type": "wfh",
    }

    SheetsService.sync_request(req)

    color = get_cell_color(sheet, row, col)
    assert color is not None, "Expected color, got None"
    assert abs(color.get("green", 0) - (118 / 255.0)) < 0.05, (
        f"Expected Green-ish, got {color}"
    )


def test_delete_request(sheet_context):
    sheet = sheet_context["sheet"]
    row = sheet_context["user_row"]
    date_obj = sheet_context["base_date"] + timedelta(days=4)

    col = find_date_col(sheet, date_obj)

    # Setup: Ensure something is there first
    req = {
        "id": "test-req-5",
        "created_by": TEST_SLACK_ID,
        "start_date": date_obj.strftime("%Y-%m-%d"),
        "end_date": date_obj.strftime("%Y-%m-%d"),
        "type": "leave",
        "meta_data": {"leave_type": "full_day"},
    }
    SheetsService.sync_request(req)
    # Verify it was written
    val = sheet.cell(row, col).value
    assert float(val) == -8.0, "Setup failed: value not written"

    # Action: Delete
    SheetsService.delete_request(req)

    # Verify: Empty/White
    val = sheet.cell(row, col).value
    assert val in [None, "", 0, "0"], (
        f"Expected empty, got {val}"
    )  # gspread might return "" or None

    color = get_cell_color(sheet, row, col)
    is_white = (not color) or (color.get("red") == 1 and color.get("green") == 1)
    assert is_white, f"Expected no color (white), got {color}"
