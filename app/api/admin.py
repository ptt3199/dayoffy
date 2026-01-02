import calendar
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..core import get_logger
from ..core.config import settings
from ..models.user import UserModel
from ..services.dynamodb_service import DynamoDBService
from ..services.s3_service import S3Service
from ..services.slack_service import SlackService
from .auth import get_current_admin

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
logger = get_logger(__name__)

router = APIRouter(dependencies=[Depends(get_current_admin)])
db = DynamoDBService()
s3 = S3Service()
slack_service = SlackService()


# --- Models ---
class UserResponse(BaseModel):
    slack_id: str
    full_name: str
    leave_balance: float
    is_active: bool = True


class UpdateUserRequest(BaseModel):
    slack_id: str
    full_name: Optional[str] = None
    leave_balance: Optional[float] = None


class UserCreate(BaseModel):
    slack_id: str
    full_name: str
    leave_balance: float = 0.0


class HolidayConfig(BaseModel):
    items: List[str]  # ["2024-01-01", ...]
    cutoff_date: Optional[str] = None  # "2024-01-19"


class SlackReportRequest(BaseModel):
    text: str


# --- User Endpoints ---
@router.get("/admin/users", response_model=List[UserResponse])
async def get_users():
    users_data = db.get_all_users()
    users = []
    for u in users_data:
        u["leave_balance"] = float(u.get("leave_balance", 0.0))
        users.append(UserResponse(**u))
    return users


@router.post("/admin/users")
async def create_or_update_user(
    slack_id: Annotated[str, Form()],
    full_name: Annotated[str, Form()],
    leave_balance: Annotated[float, Form()] = 0.0,
    is_active: Annotated[
        Optional[bool], Form()
    ] = None,  # HTMX sends text "on" or null? Form can handle "on" as True?
    # Form() handling of checkboxes: If unchecked, field is missing. Default=False.
    # But for is_active, missing might mean unchecked IF it's in the form.
    # Wait, simple: is_active: Annotated[bool, Form()] = False
):
    # Form checkbox: sent as 'on' if checked, missing if not.
    # We rely on FastAPI/Starlette Form parsing? No, FastAPI handles bool from 'on'/'true'/'1' etc.
    # If missing, it uses default.

    user_model = UserModel(
        slack_id=slack_id,
        full_name=full_name,
        leave_balance=leave_balance,
        is_active=True if is_active else False,
    )
    db.create_user(user_model)
    users = await get_users()
    rows_html = ""
    for u in users:
        active_badge = (
            '<span class="badge badge-success badge-sm">Active</span>'
            if u.is_active
            else '<span class="badge badge-ghost badge-sm">Inactive</span>'
        )
        rows_html += f"""
        <tr class="border-b">
            <td class="p-2 badge badge-neutral text-code">{u.slack_id}</td>
            <td class="p-2 font-medium">{u.full_name}</td>
            <td class="p-2 font-bold text-accent">{u.leave_balance} days</td>
            <td class="p-2">{active_badge}</td>
            <td class="p-2 flex gap-2">
                <button class="btn btn-ghost btn-sm text-accent" onclick="editUser('{u.slack_id}', '{u.full_name}', {u.leave_balance}, {str(u.is_active).lower()})">
                    Edit
                </button>
                <button class="btn btn-ghost btn-sm text-error" hx-delete="/api/admin/users/{u.slack_id}" hx-target="#user-list" hx-swap="innerHTML" hx-confirm="Are you sure?">
                    Delete
                </button>
            </td>
        </tr>
        """
    return HTMLResponse(content=rows_html)


@router.delete("/admin/users/{slack_id}")
async def delete_user(slack_id: str):
    db.delete_user(slack_id)
    # Return updated rows
    users = await get_users()
    rows_html = ""
    for u in users:
        rows_html += f"""
        <tr class="border-b">
            <td class="p-2 badge badge-neutral text-code">{u.slack_id}</td>
            <td class="p-2 font-medium">{u.full_name}</td>
            <td class="p-2 font-bold text-accent">{u.leave_balance} days</td>
            <td class="p-2 flex gap-2">
                <button class="btn btn-ghost btn-sm text-accent" onclick="editUser('{u.slack_id}', '{u.full_name}', {u.leave_balance})">
                    Edit
                </button>
                <button class="btn btn-ghost btn-sm text-error" hx-delete="/api/admin/users/{u.slack_id}" hx-target="#user-list" hx-swap="innerHTML" hx-confirm="Are you sure?">
                    Delete
                </button>
            </td>
        </tr>
        """
    return HTMLResponse(content=rows_html)


@router.post("/admin/users/bulk")
async def bulk_create_users(users: List[UserCreate]):
    count = 0
    for u in users:
        user_model = UserModel(**u.model_dump())
        db.create_user(user_model)
        count += 1
    return {"message": f"Successfully created {count} users", "count": count}


# --- Helper Functions ---
def _parse_and_persist_sync(month: str, contents: bytes, file_type: str) -> int:
    """Parses file (Matrix Format) and saves check-in records to DB."""
    logger.info(f"Parsing file for month {month} (Matrix Format)")
    rows = []
    try:
        if file_type == "xls":
            import xlrd

            workbook = xlrd.open_workbook(file_contents=contents)
            sheet = workbook.sheet_by_index(0)
            for row_idx in range(sheet.nrows):
                rows.append(sheet.row_values(row_idx))
        else:
            import io

            import openpyxl

            workbook = openpyxl.load_workbook(io.BytesIO(contents), data_only=True)
            sheet = workbook.active
            for row in sheet.iter_rows(values_only=True):
                rows.append(list(row))
    except Exception as e:
        logger.error(f"Error reading file: {e}")
        raise e

    # Fetch User Map
    all_users = db.get_all_users()
    name_map = {u["full_name"].lower().strip(): u["slack_id"] for u in all_users}
    # Also map by code/slack_id if provided in col 0
    # Assuming Col 0 is "Mã nhân viên" -> match against slack_id or some employee code?
    # User model has `slack_id`. Let's assume Col 0 might match `slack_id` directly or we rely on Name (Col 1).
    # Plan says: Col 0: Code, Col 1: Name.
    # We will try to match by Name (Col 1) first as it's more reliable if codes vary.
    # Future improvement: Link Code to User.

    items_to_write = []
    pk = f"MONTH#{month}"  # PK based on month

    # Skip header (Row 0)
    for row_idx, row in enumerate(rows):
        if row_idx == 0:
            continue
        if len(row) < 3:
            continue

        # Col 0: Code (Unused for now, or use as fallback?)
        # Col 1: Name
        name_cell = row[1]
        if not isinstance(name_cell, str) or not name_cell.strip():
            continue

        name_str = name_cell.strip()

        # Link User
        slack_id = name_map.get(name_str.lower())
        user_key = f"USER#{slack_id}" if slack_id else f"UNKNOWN#{name_str}"
        real_slack_id = slack_id if slack_id else None

        # Iterate Days (Col 2 onwards)
        # Col 2 -> Day 1
        # Col 3 -> Day 2
        for col_idx in range(2, len(row)):
            cell_val = row[col_idx]
            # Logic: Anything non-empty is a check-in
            if cell_val is None or str(cell_val).strip() == "":
                continue

            day = col_idx - 2 + 1
            # Construct Date YYYY-MM-DD
            # Handle Feb 30 etc gracefully?
            try:
                date_str = f"{month}-{day:02d}"
                # Validate date exists
                datetime.strptime(date_str, "%Y-%m-%d")
            except ValueError:
                continue  # Invalid date (e.g. Feb 30), skip

            # Format check-in time? Cell content might be time, or just "x"
            checkin_time = str(cell_val).strip()

            items_to_write.append(
                {
                    "pk": pk,
                    "sk": f"{user_key}#DATE#{date_str}",
                    "checkin_time": checkin_time,
                    "user_name": name_str,
                    "slack_id": real_slack_id,
                    "date": date_str,
                    "created_at": datetime.utcnow().isoformat(),
                }
            )

    # Batch Write to DynamoDB
    if items_to_write:
        db.batch_write_checkins(items_to_write)

    return len(items_to_write)


def _perform_analysis_sync(
    month: str, holidays: List[str], cutoff_date: Optional[str] = None
) -> dict:
    """Analyzes check-ins from DB against config."""
    # 1. Define Target Dates (Tue, Wed, Thu)
    target_dates = []
    try:
        m_date = datetime.strptime(month, "%Y-%m").date()

        # Parse Cutoff
        c_date = None
        if cutoff_date:
            try:
                c_date = datetime.strptime(cutoff_date, "%Y-%m-%d").date()
            except ValueError:
                pass

        _, last_day = calendar.monthrange(m_date.year, m_date.month)
        for day in range(1, last_day + 1):
            d = m_date.replace(day=day)

            # If cutoff set, stop if we pass it
            if c_date and d > c_date:
                break

            # 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
            # We want Tue(1), Wed(2), Thu(3)
            if d.weekday() in [1, 2, 3]:
                if d.isoformat() not in holidays:
                    target_dates.append(d.isoformat())
    except ValueError:
        return {}

    # 2. Fetch Data
    checkins = db.get_checkins(month)  # List of dicts
    # Build map: slack_id -> set(dates)
    checkin_map = {}

    # Also need user list to detect who didn't check in at all
    all_users = db.get_all_users()
    active_users = {
        u["slack_id"]: u["full_name"] for u in all_users if u.get("is_active", True)
    }

    for item in checkins:
        sid = item.get("slack_id")
        if not sid:
            continue  # Unknown user
        if sid not in checkin_map:
            checkin_map[sid] = {}
        # Store value to distinguish WFH/Leave codes
        checkin_map[sid][item["date"]] = item.get("checkin_time", "")

    # Fetch Requests (Approved)
    start_date_str = f"{month}-01"
    end_date_str = f"{month}-{last_day}"

    discrepancies = []
    summary_list = []

    for slack_id, full_name in active_users.items():
        user_checkins_dict = checkin_map.get(slack_id, {})
        user_dates = set(user_checkins_dict.keys())

        # Get Requests
        reqs = db.get_approved_requests(slack_id, start_date_str, end_date_str)
        print(
            f"[DEBUG] User {full_name} ({slack_id}): Found {len(reqs)} approved requests between {start_date_str} and {end_date_str}"
        )

        # Calculate Stats from DB Requests
        db_leave_days = 0.0
        db_wfh_days = 0.0
        request_leave_dates = set()
        request_wfh_dates = set()

        for r in reqs:
            print(
                f"  [DEBUG] Processing Request: {r.get('id')} Type={r.get('type')} Days={r.get('total_days')}"
            )
            # Expand request range to days
            try:
                r_start = datetime.strptime(r["start_date"], "%Y-%m-%d").date()
                r_end = datetime.strptime(r["end_date"], "%Y-%m-%d").date()
                delta = r_end - r_start
                for i in range(delta.days + 1):
                    day_str = (r_start + timedelta(days=i)).isoformat()
                    # Only map if strictly within analyzed month?
                    # Simpler to just add, intersection check comes later if needed.
                    if str(r.get("type", "")).lower() == "leave":
                        request_leave_dates.add(day_str)
                    elif str(r.get("type", "")).lower() == "wfh":
                        request_wfh_dates.add(day_str)
            except ValueError:
                continue

            if str(r.get("type", "")).lower() == "leave":
                db_leave_days += float(r.get("total_days", 0))
            elif str(r.get("type", "")).lower() == "wfh":
                db_wfh_days += float(r.get("total_days", 0))

        # Calculate Stats from Excel Codes
        excel_leave_count = 0
        excel_wfh_count = 0
        excel_normal_count = 0

        # Categorize excel entries
        for d_str, val in user_checkins_dict.items():
            v = str(val).strip().upper()
            # print(f"    [DEBUG] '{full_name}' Date={d_str} Value='{val}' Parsed='{v}'")

            if v in ["P", "L", "OFF", "NGHI", "LEAVE"]:
                excel_leave_count += 1
                print(f"[DEBUG] {full_name}: MATCH LEAVE for {d_str} (Val={v})")
            elif v in ["W", "WFH", "H", "HOME"]:
                excel_wfh_count += 1
                print(f"[DEBUG] {full_name}: MATCH WFH for {d_str} (Val={v})")
            else:
                # Debugging normal check-ins too just to be sure we aren't missing something obviously wrong
                # print(f"[DEBUG] {full_name}: Normal check-in for {d_str} (Val={v})")
                excel_normal_count += 1

        if excel_leave_count > 0 or excel_wfh_count > 0:
            print(
                f"[DEBUG] User {full_name}: Excel Codes Found -> Leave={excel_leave_count}, WFH={excel_wfh_count}"
            )

        # Total Stats (Hybrid: DB + Excel Codes)
        # We assume Excel codes are "Ad-hoc" days not in DB, OR DB overrides.
        # But simply adding them might double count if user has Request AND puts "L" in Excel.
        # Let's trust Excel classification for the specific Date if present.

        # Real Check-in Count = Normal (non-code) entries
        real_checkin_count = excel_normal_count

        # Total Leave = DB Requests Total + Excel "P" codes (if avoiding double count?)
        # Simple approach: Assume distinct sources for now, or just sum.
        # If user puts "P" in Excel, it counts as 1.
        # If user has DB request, it counts as N.
        # We'll display the sum.
        total_leave = db_leave_days + excel_leave_count
        total_wfh = db_wfh_days + excel_wfh_count

        # Check Targets (Missing Dates)
        missing_dates = []
        for d in target_dates:
            # Present if in Excel (regardless of code)
            if d in user_dates:
                continue
            # Present if in DB Requests (Leave or WFH)
            if d in request_leave_dates:
                continue
            if d in request_wfh_dates:
                continue

            missing_dates.append(d)

        for md in missing_dates:
            discrepancies.append(
                {"name": full_name, "date": md, "status": "Missing Check-in"}
            )

        summary_list.append(
            {
                "name": full_name,
                "count": real_checkin_count,
                "leave_days": total_leave,
                "wfh_days": total_wfh,
                "total_days": real_checkin_count + total_leave + total_wfh,
                "dates": sorted(list(user_dates)),
                "slack_id": slack_id,
            }
        )

    return {
        "discrepancies": discrepancies,
        "summary": sorted(summary_list, key=lambda x: x["name"]),
        "updated_at": datetime.now().isoformat(),
        "holidays": holidays,
    }


# --- New Check-in Endpoints ---


@router.get("/admin/check-in/config/{month}")
async def get_checkin_config(month: str):
    """Get holiday config for month."""
    config = db.get_monthly_config(month)
    return {
        "holidays": config.get("holidays", []),
        "cutoff_date": config.get("cutoff_date"),
        "updated_at": config.get("updated_at"),
    }


@router.post("/admin/check-in/config/{month}")
async def update_checkin_config(month: str, config: HolidayConfig):
    """Update holiday config."""
    updates = {"holidays": config.items}
    if config.cutoff_date is not None:
        updates["cutoff_date"] = config.cutoff_date

    db.update_monthly_config(month, updates)
    return {"status": "ok", "holidays": config.items}


@router.post("/admin/check-in/ingest")
async def ingest_checkin(
    month: Annotated[str, Form()], file: Annotated[UploadFile, File()]
):
    """Upload -> Parse -> DB -> S3."""
    if not file.filename.endswith((".xls", ".xlsx", ".csv")):
        raise HTTPException(400, "Invalid format")

    ext = file.filename.split(".")[-1]
    ft = "xls" if ext == "xls" else "xlsx"
    contents = await file.read()

    # 1. Archive to S3
    s3_key = f"archives/checkin/{month}.{ext}"
    s3.upload_file(contents, s3_key)

    # 2. Parse & Persist (Async/Threadpool)
    # First, clear existing data for this month to prevent "Union" merge issues
    await run_in_threadpool(db.delete_monthly_checkins, month)

    count = await run_in_threadpool(_parse_and_persist_sync, month, contents, ft)

    # 3. Mark config as having data?
    db.update_monthly_config(month, {"has_data": True})

    return {"message": f"Ingested {count} records", "month": month}


@router.post("/admin/check-in/analyze/{month}")
async def analyze_checkin_db(month: str):
    """Perform analysis using DB data + Config."""
    # 1. Get Config
    config = db.get_monthly_config(month)
    holidays = config.get("holidays", [])
    cutoff_date = config.get("cutoff_date")

    # 2. Analyze
    result = await run_in_threadpool(
        _perform_analysis_sync, month, holidays, cutoff_date
    )

    return result


@router.post("/admin/check-in/send-report")
async def send_report_to_slack(req: SlackReportRequest):
    """Send analysis report to the configured Slack channel."""
    if not settings.SLACK_REPORT_CHANNEL_ID:
        raise HTTPException(
            status_code=400,
            detail="SLACK_REPORT_CHANNEL_ID is not configured in settings.",
        )

    ts, channel = slack_service.post_to_channel(
        channel_id=settings.SLACK_REPORT_CHANNEL_ID, text=req.text
    )

    if not ts:
        raise HTTPException(status_code=500, detail="Failed to send message to Slack.")

    return {"status": "ok", "ts": ts, "channel": channel}


@router.get("/admin/check-in/history")
async def list_history_db():
    """List months that have data/config."""
    # Since we don't have a "List all Configs" easily (without scan),
    # We can Scan the Config table. It's small (1 entry per month).
    table = db.get_config_table()
    # Handle permissions/error if table not exists?
    # db.get_monthly_config handles table resource creation but scan needs table to exist.
    try:
        resp = table.scan()
        items = resp.get("Items", [])
        # Filter/Format
        history = []
        for item in items:
            m = item["pk"].replace("CONFIG#", "")
            history.append(
                {
                    "month": m,
                    "source": "database",
                    "status": "Ready" if item.get("has_data") else "Config Only",
                    "updated_at": item.get("updated_at"),
                }
            )
        return sorted(history, key=lambda x: x["month"], reverse=True)
    except Exception as e:
        logger.error(f"Error listing history: {e}")
        return []
