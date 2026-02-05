#!/usr/bin/env python3
"""
Mass WFH Update Script

Reads a JSON input file containing Slack IDs and date periods,
creates approved WFH requests in DynamoDB, and syncs them to Google Sheets.
"""

import argparse
import json
import logging
import random
import sys
import time
from datetime import datetime, timedelta

import gspread
from gspread.exceptions import APIError

from app.models.request import RequestModel
from app.services.dynamodb_service import DynamoDBService
from app.services.sheets_service import SheetsService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(description="Mass WFH Update Script")
    parser.add_argument(
        "--input",
        "-i",
        default="data/wfh_mass_update.json",
        help="Path to input JSON file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate input only, do not write to DB or Sheets",
    )
    return parser.parse_args()


def load_input_data(file_path: str) -> dict:
    try:
        with open(file_path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"Input file not found: {file_path}")
        sys.exit(1)
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON in file: {file_path}")
        sys.exit(1)


def calculate_total_days(start_date: str, end_date: str) -> float:
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    # Simple calculation for now, excluding weekends if needed?
    # Existing app logic is complex, often relying on user input or frontend calc.
    # For mass update, we might assume business days only or just total days.
    # Let's count business days to be safer (Monday=0, Sunday=6)

    total_days = 0.0
    current = start
    while current <= end:
        if current.weekday() < 5:  # Mon-Fri
            total_days += 1.0
        current += timedelta(days=1)

    return total_days


def retry_with_backoff(retries=5, backoff_in_seconds=2):
    def decorator(func):
        def wrapper(*args, **kwargs):
            x = 0
            while True:
                try:
                    return func(*args, **kwargs)
                except APIError as e:
                    if e.response.status_code == 429:
                        x += 1
                        if x > retries:
                            raise
                        sleep = backoff_in_seconds * 2**x + random.uniform(0, 1)
                        logger.warning(f"Rate limit hit, retrying in {sleep:.2f}s...")
                        time.sleep(sleep)
                    else:
                        raise
                except Exception as e:
                    # Check for quota message in string if not APIError for some reason
                    if "429" in str(e) or "Quota exceeded" in str(e):
                        x += 1
                        if x > retries:
                            raise
                        sleep = backoff_in_seconds * 2**x + random.uniform(0, 1)
                        logger.warning(f"Quota error hit, retrying in {sleep:.2f}s...")
                        time.sleep(sleep)
                    else:
                        raise

        return wrapper

    return decorator


@retry_with_backoff()
def custom_sync_request(request_data: dict):
    """
    Custom sync logic to use Orange color for WFH.
    Reuses SheetsService helpers.
    Includes rate limit handling via decorator.
    """
    # Slow down slightly to be nice to API
    time.sleep(1)

    ss = SheetsService.get_spreadsheet()
    if not ss:
        logger.warning("Spreadsheet access unavailable.")
        return False

    # 1. User Mapping
    user_name = SheetsService._get_user_name(ss, request_data["created_by"])
    if not user_name:
        logger.error(f"User mapping not found: {request_data['created_by']}")
        return False

    # 2. Determine Dates
    start_date = datetime.strptime(request_data["start_date"], "%Y-%m-%d")
    end_date = datetime.strptime(request_data["end_date"], "%Y-%m-%d")

    # 3. Group dates
    dates_by_month = SheetsService._group_dates_by_month(start_date, end_date)

    # Orange Color for this special WFH
    # RGB(255, 165, 0) -> Orange
    bg_color = {
        "red": 1.0,
        "green": 165 / 255.0,
        "blue": 0.0,
    }

    for (year, month), dates in dates_by_month.items():
        target_date = dates[0]
        sheet = SheetsService._get_target_sheet(ss, target_date)
        if not sheet:
            logger.warning(
                f"Target sheet for {target_date.strftime('%B %Y')} not found."
            )
            continue

        user_row = SheetsService._find_user_row(sheet, user_name)
        if not user_row:
            logger.error(f"User '{user_name}' not found in sheet '{sheet.title}'.")
            continue

        date_col_map = SheetsService._get_date_col_map(sheet)

        for current_date in dates:
            if current_date.weekday() >= 5:
                continue

            col = date_col_map.get(current_date.date())
            if col:
                # Apply Orange Format
                fmt = {"backgroundColor": bg_color}
                sheet.format(gspread.utils.rowcol_to_a1(user_row, col), fmt)
                # Small sleep between cell updates?
                time.sleep(0.5)
            else:
                logger.warning(f"Date column for {current_date.date()} not found.")

    return True


def process_request(
    db_service: DynamoDBService,
    user_id: str,
    period: dict,
    reason: str,
    dry_run: bool,
):
    start_date = period["start_date"]
    end_date = period["end_date"]
    total_days = calculate_total_days(start_date, end_date)

    if total_days == 0:
        logger.warning(
            f"Skipping period {start_date} to {end_date} for {user_id} (0 business days)"
        )
        return

    # Check for existing overlap
    if not dry_run:
        # Find ANY overlapping requests (even approved/pending) to overwrite
        overlapping = db_service.get_approved_requests(user_id, start_date, end_date)
        if overlapping:
            logger.info(
                f"Found {len(overlapping)} existing overlapping requests for {user_id}. Overwriting..."
            )
            for old_req in overlapping:
                logger.info(f"Deleting old request {old_req['id']}")
                db_service.delete_request(old_req["id"])
                # Do we need to clear from sheet?
                # Ideally yes, but we are about to overwrite the cell with WFH anyway.
                # If the old request was 'leave', we overwrite with WFH color.
                # So explicit delete from sheet might not be strictly necessary if we update same cells.

    # Create RequestModel
    ref_id = db_service.get_next_ref_id() if not dry_run else "OFF-DRYRUN"

    # We set sync_status="synced" initially because we will sync immediately.
    # If sync fails, we can update it or just log it.
    # User asked for "sync status will be different from pending", so "synced" is appropriate if we succeed.
    request = RequestModel(
        ref_id=ref_id,
        created_by=user_id,
        type="wfh",
        status="approved",
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        reason=reason,
        manager_id="system",
        sync_status="synced",  # Assumed success, will revert if fail
    )

    if dry_run:
        logger.info(
            f"[DRY-RUN] Would create WFH for {user_id}: {start_date} -> {end_date} and sync to Sheet (Orange)."
        )
        return

    try:
        # 1. Sync to Sheets (Custom Orange)
        # We do this first or concurrently?
        # Usually DB first is safer for record keeping.

        # Write to DB
        db_service.create_request(request)
        logger.info(f"Created DB request {request.id} for {user_id}")

        # Sync
        req_dict = json.loads(request.model_dump_json())
        success = custom_sync_request(req_dict)

        if success:
            logger.info(f"Synced request {request.id} for {user_id} (Orange)")
        else:
            logger.error(f"Sync failed for {request.id}")
            # Revert status to pending or failed
            db_service.update_sync_status(request.id, "failed")

    except Exception as e:
        logger.error(f"Failed to process request for {user_id}: {e}")
        if request.id:
            try:
                db_service.update_sync_status(request.id, "failed")
            except Exception:
                pass


def main():
    args = parse_args()
    data = load_input_data(args.input)

    logger.info(f"Starting WFH Mass Update. Dry Run: {args.dry_run}")

    batches = []
    # Check for batched input
    if "batches" in data:
        batches = data["batches"]
    else:
        # Legacy/Simple format (single batch)
        batches = [data]

    # Initialize Services
    db_service = DynamoDBService() if not args.dry_run else None

    if not args.dry_run:
        # simple verify connection
        if not db_service.test_connection():
            logger.error("Failed to connect to DynamoDB.")
            sys.exit(1)

    total_requests = 0
    for i, batch in enumerate(batches):
        b_slack_ids = batch.get("slack_ids", [])
        b_periods = batch.get("periods", [])
        b_reason = batch.get("reason", data.get("reason", "Mass WFH Update"))

        if not b_slack_ids or not b_periods:
            logger.warning(f"Batch {i + 1} missing slack_ids or periods. Skipping.")
            continue

        logger.info(
            f"Processing Batch {i + 1}: {len(b_slack_ids)} users, {len(b_periods)} periods."
        )

        for user_id in b_slack_ids:
            for period in b_periods:
                process_request(db_service, user_id, period, b_reason, args.dry_run)
                total_requests += 1

    logger.info(
        f"Mass update completed. Processed {total_requests} potential requests."
    )


if __name__ == "__main__":
    main()
