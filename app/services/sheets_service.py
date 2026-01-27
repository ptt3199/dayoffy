import json
from datetime import datetime, timedelta

import gspread
from google.oauth2.service_account import Credentials

from ..core import get_logger, settings

logger = get_logger(__name__)


class SheetsService:
    _client = None
    _spreadsheet = None

    @classmethod
    def get_client(cls):
        if cls._client:
            return cls._client

        if not settings.GOOGLE_SHEETS_CREDENTIALS_JSON:
            logger.warning("GOOGLE_SHEETS_CREDENTIALS_JSON not set.")
            return None

        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]

        try:
            creds_dict = json.loads(settings.GOOGLE_SHEETS_CREDENTIALS_JSON)
            creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
            logger.info("Loaded Google Sheets credentials from JSON string.")

            cls._client = gspread.authorize(creds)
            return cls._client
        except Exception as e:
            logger.error(f"Failed to create Sheets client: {e}")
            return None

    @classmethod
    def get_spreadsheet(cls):
        if cls._spreadsheet:
            return cls._spreadsheet

        client = cls.get_client()
        if not client:
            return None

        if not settings.GOOGLE_SHEET_ID:
            logger.warning("GOOGLE_SHEET_ID not set.")
            return None

        try:
            cls._spreadsheet = client.open_by_key(settings.GOOGLE_SHEET_ID)
            return cls._spreadsheet
        except Exception as e:
            logger.error(f"Failed to open spreadsheet: {e}")
            return None

    @staticmethod
    def sync_request(request_data: dict):
        ss = SheetsService.get_spreadsheet()
        if not ss:
            logger.warning("Spreadsheet access unavailable, looking sync.")
            return

        try:
            # 1. User Mapping
            user_name = SheetsService._get_user_name(ss, request_data["created_by"])
            if not user_name:
                logger.error(
                    f"User mapping not found for Slack ID: {request_data['created_by']}"
                )
                return

            # 2. Determine Dates
            start_date = datetime.strptime(request_data["start_date"], "%Y-%m-%d")
            end_date = datetime.strptime(request_data["end_date"], "%Y-%m-%d")

            # 3. Group dates by (year, month)
            dates_by_month = SheetsService._group_dates_by_month(start_date, end_date)

            for (year, month), dates in dates_by_month.items():
                # Determine Target Sheet for this month group
                # We need a representative date for _get_target_sheet, ANY date in the group works.
                # dates[0] is fine.
                target_date = dates[0]
                sheet = SheetsService._get_target_sheet(ss, target_date)

                if not sheet:
                    logger.warning(
                        f"Target sheet for {target_date.strftime('%B %Y')} not found. Skipping dates for this month."
                    )
                    continue

                # 4. Find User Row (Column D) for this sheet
                user_row = SheetsService._find_user_row(sheet, user_name)
                if not user_row:
                    logger.error(
                        f"User '{user_name}' not found in sheet '{sheet.title}'."
                    )
                    continue

                # 5. Find Date Columns (Row 2) using map
                date_col_map = SheetsService._get_date_col_map(sheet)

                for current_date in dates:
                    # Skip weekends
                    if current_date.weekday() >= 5:  # 5=Saturday, 6=Sunday
                        continue

                    col = date_col_map.get(current_date.date())
                    if col:
                        SheetsService._update_cell(sheet, user_row, col, request_data)
                    else:
                        logger.warning(
                            f"Date column for {current_date.date()} not found in '{sheet.title}'."
                        )

            logger.info(
                f"Successfully synced request {request_data.get('id')} for {user_name}"
            )

        except Exception as e:
            logger.error(f"Error syncing request to Sheets: {e}", exc_info=True)

    @staticmethod
    def delete_request(request_data: dict):
        ss = SheetsService.get_spreadsheet()
        if not ss:
            logger.warning("Spreadsheet access unavailable, skipping delete.")
            return

        try:
            # 1. User Mapping
            user_name = SheetsService._get_user_name(ss, request_data["created_by"])
            if not user_name:
                logger.error(
                    f"User mapping not found for Slack ID: {request_data['created_by']}"
                )
                return

            # 2. Determine Dates
            start_date = datetime.strptime(request_data["start_date"], "%Y-%m-%d")
            end_date = datetime.strptime(request_data["end_date"], "%Y-%m-%d")

            # 3. Group dates by (year, month)
            dates_by_month = SheetsService._group_dates_by_month(start_date, end_date)

            for (year, month), dates in dates_by_month.items():
                target_date = dates[0]
                sheet = SheetsService._get_target_sheet(ss, target_date)

                if not sheet:
                    logger.warning(
                        f"Target sheet for {target_date.strftime('%B %Y')} not found. Skipping dates for this month."
                    )
                    continue

                # 4. Find User Row
                user_row = SheetsService._find_user_row(sheet, user_name)
                if not user_row:
                    logger.error(
                        f"User '{user_name}' not found in sheet '{sheet.title}'."
                    )
                    continue

                # 5. Find Date Columns
                date_col_map = SheetsService._get_date_col_map(sheet)

                for current_date in dates:
                    # Skip weekends
                    if current_date.weekday() >= 5:
                        continue

                    col = date_col_map.get(current_date.date())
                    if col:
                        # Clear cell (value and format)
                        SheetsService._clear_cell(sheet, user_row, col)
                    else:
                        logger.warning(
                            f"Date column for {current_date.date()} not found in '{sheet.title}'."
                        )

            logger.info(
                f"Successfully deleted request {request_data.get('id')} for {user_name}"
            )

        except Exception as e:
            logger.error(f"Error deleting request from Sheets: {e}", exc_info=True)

    @staticmethod
    def _group_dates_by_month(start_date, end_date):
        """
        Groups dates in the range [start_date, end_date] by (year, month).
        Returns a dict: { (year, month): [datetime_objects] }
        """
        if start_date > end_date:
            return {}

        groups = {}
        current_date = start_date
        while current_date <= end_date:
            key = (current_date.year, current_date.month)
            if key not in groups:
                groups[key] = []
            groups[key].append(current_date)
            current_date += timedelta(days=1)
        return groups

    @staticmethod
    def _get_user_name(ss, slack_id):
        try:
            map_sheet = ss.worksheet("Define category")
        except gspread.WorksheetNotFound:
            logger.error("Sheet 'Define category' not found.")
            return None

        # Logic from JS: getRange(1, 8, lastRow, 3).
        # Col 8 (H) = Generic Name/FullName? JS said `mapData[i][0]` from the slice is Name.
        # Col 10 (J) = Slack ID.

        # Let's read columns H to J.
        # gspread: get_values("H:J")
        values = map_sheet.get_values("H:J")

        for row in values:
            if len(row) >= 3 and row[2] == slack_id:
                return row[0]
        return None

    @staticmethod
    def _get_target_sheet(ss, date_obj):
        month_name = date_obj.strftime("%B")
        year = date_obj.year

        name1 = f"Forecast {month_name} {year}"
        name2 = f"{month_name} {year}"

        try:
            return ss.worksheet(name1)
        except gspread.WorksheetNotFound:
            pass

        try:
            return ss.worksheet(name2)
        except gspread.WorksheetNotFound:
            pass

        return None

    @staticmethod
    def _find_user_row(sheet, user_name):
        # JS: Checks Column D (Index 4)
        try:
            cell = sheet.find(user_name, in_column=4)
            return cell.row
        except Exception:
            # gspread.find raises CellNotFound if not found in some versions,
            # or returns None.
            # We catch generic exception to be safe given the import error.
            return None

    @staticmethod
    def _get_date_col_map(sheet):
        # JS: Checks Row 2
        # Returns dict: { date_obj: col_index }
        row_values = sheet.row_values(2)
        date_map = {}

        for idx, val in enumerate(row_values):
            # Val likely string "2023-10-25" or similar depending on sheet formatting
            # gspread returns strings usually unless value_render_option is adjusted,
            # but if it matches user locale it might be tricky.
            # Assuming simplified format or trying to parse.
            # JS code uses `new Date(cellVal)` which is robust.
            # gspread with value_render_option='UNFORMATTED_VALUE' might return serial number for dates.
            # Let's try basic parsing first, assuming standard YYYY-MM-DD or MM/DD/YYYY provided by Sheets API default

            # Actually, robust way is to check the value.
            if not val:
                continue

            try:
                # Try parsing standard ISO
                d = datetime.strptime(str(val), "%Y-%m-%d").date()
                date_map[d] = idx + 1
                continue
            except ValueError:
                pass

            # Try parsing with slashes
            try:
                d = datetime.strptime(str(val), "%Y/%m/%d").date()
                date_map[d] = idx + 1
                continue
            except ValueError:
                pass

            # If it's a serial number (float/int), we need to convert.
            # But default `row_values` is formatted string.
            # If the sheet displays "25-Oct", parsing is hard.
            # LIMITATION: This might be fragile compared to JS `instanceof Date`.
            # To be safe, we might need `value_render_option='SERIAL_NUMBER'` but mixed types in row 2 is messy.
            # Let's rely on string for now, but log if we struggle.

            # Attempt fuzzy parse or specific format used in Japanese sheets (often YYYY/MM/DD)
            # Support '1-Dec' format (Day-Month abbreviation)
            try:
                # 1900-12-01
                d_partial = datetime.strptime(str(val), "%d-%b").date()

                # Check for year in sheet title "Forecast December 2025" or similar
                # Simple heuristic: find first 4 digit number
                import re

                match = re.search(r"\d{4}", sheet.title)
                if match:
                    year = int(match.group(0))
                    # Handle year wrapping? If sheet is Jan 2026 and we parse Dec?
                    # Assuming the column header is for the sheet's month context.
                    d = d_partial.replace(year=year)
                    date_map[d] = idx + 1
                    continue
                else:
                    # Fallback to current year if no year in title?
                    # Or just 1900 if we can't find it (which will fail lookups for 2025)
                    # Safest is to use current year or skip.
                    # Let's use current year as fallback for robustness
                    d = d_partial.replace(year=datetime.now().year)
                    date_map[d] = idx + 1
                    continue
            except ValueError:
                pass

        if date_map:
            return date_map

        # Retrying with SERIAL_NUMBER approach for robustness if above fails?
        return SheetsService._get_date_col_map_serial(sheet)

    @staticmethod
    def _get_date_col_map_serial(sheet):
        # Get raw values to handle dates better
        row_values = sheet.get_values("2:2", value_render_option="UNFORMATTED_VALUE")[0]
        date_map = {}
        for idx, val in enumerate(row_values):
            if isinstance(val, (int, float)):
                # Google Sheets epoch is Dec 30 1899
                # Serial number
                try:
                    # Python datetime from ordinal?
                    # Excel/Sheets: 1 = 1900-01-01 (mostly).
                    # Correct epoch: datetime(1899, 12, 30)
                    base = datetime(1899, 12, 30)
                    d = (base + timedelta(days=val)).date()
                    date_map[d] = idx + 1
                except Exception:
                    pass
        return date_map

    @staticmethod
    def _update_cell(sheet, row, col, data):
        # Update cell value and format

        req_type = data.get("type")
        val = 0
        bg_color = None

        if req_type == "leave":
            val = -8  # Default for full day
            meta = data.get("meta_data", {})
            leave_type = meta.get("leave_type")

            logger.info(
                f"Syncing cell: Type={req_type}, Meta={meta}, LeaveType={leave_type}"
            )

            times = meta.get("times", {})

            # Check for custom hours or any leave type with times specified
            if times and times.get("start") and times.get("end"):
                duration = SheetsService._calculate_duration(
                    times.get("start"), times.get("end")
                )
                if duration > 0:
                    # Custom duration in hours (negative because it's leave)
                    val = -1 * duration
                else:
                    # Invalid or zero-length duration; fall back to defaults
                    logger.warning(
                        "Invalid leave times detected; falling back to default duration. "
                        "Type=%s, Meta=%s, Start=%s, End=%s",
                        req_type,
                        meta,
                        times.get("start"),
                        times.get("end"),
                    )
                    if leave_type in ["morning", "afternoon"]:
                        val = -4
                    # else keep existing default (-8 for full day)
            elif leave_type in ["morning", "afternoon"]:
                val = -4

        elif req_type == "wfh":
            # Value? JS didn't set value for WFH, only background.
            # "cell.setBackground("#274e13");" only for WFH
            # "cell.setValue(val);" only for Leave?
            # JS Logic:
            # if wfh -> set bg. (Does it clear value? No)
            # if leave -> set val. (Does it clear bg? No)
            bg_color = {
                "red": 56 / 255.0,
                "green": 118 / 255.0,
                "blue": 29 / 255.0,
            }  # RGB(56, 118, 29)

        # Batching would be better but let's do direct updates
        if req_type == "leave":
            sheet.update_cell(row, col, val)
        elif req_type == "wfh":
            # Formatting requires API call
            fmt = {"backgroundColor": bg_color}
            sheet.format(gspread.utils.rowcol_to_a1(row, col), fmt)

    @staticmethod
    def _clear_cell(sheet, row, col):
        # Clear value
        sheet.update_cell(row, col, "")
        # Clear format (background color)
        fmt = {"backgroundColor": None}  # Or white? None resets to default
        # Note: clearing format might remove borders too if not careful.
        # But 'userEnteredFormat' usually just overrides.
        # Let's try explicit white if None doesn't work as expected, but None is API standard for clear.
        sheet.format(gspread.utils.rowcol_to_a1(row, col), fmt)

    @staticmethod
    def _calculate_duration(start_str, end_str):
        if not start_str or not end_str:
            return 0
        try:
            sh, sm = map(int, start_str.split(":"))
            eh, em = map(int, end_str.split(":"))
            start_val = sh + sm / 60
            end_val = eh + em / 60
            return max(0, end_val - start_val)
        except Exception:
            return 0
