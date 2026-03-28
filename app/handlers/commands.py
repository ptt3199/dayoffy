from datetime import datetime, timedelta

from slack_bolt import Ack

from ..core import settings, validators
from ..models.request import RequestMetaData, RequestModel
from ..services.dynamodb_service import DynamoDBService
from ..ui.modals import ModalBuilder


def open_request_modal(client, trigger_id):
    client.views_open(trigger_id=trigger_id, view=ModalBuilder.get_request_modal())


def parse_command_text(text: str):
    """
    Parses the command text: type date reason
    Supports date formats:
    - DDMMYY (e.g. 101225)
    - DDMMYY-DDMMYY (e.g. 101225-060126)
    - today/tomorrow
    Returns a dict with parsed values or None if invalid.
    """
    if not text:
        return None

    parts = text.split()

    # Check for help command
    if len(parts) >= 1 and parts[0].lower() == "help":
        return {"type": "help"}

    if len(parts) < 2:
        return None

    req_type = parts[0].lower()
    date_str = parts[1].lower()
    reason = " ".join(parts[2:]) if len(parts) > 2 else "No reason provided"

    if req_type not in ["leave", "wfh"]:
        return None

    start_date = None
    end_date = None

    # Date parsing
    if date_str == "today":
        start_date = datetime.now().strftime("%Y-%m-%d")
        end_date = start_date
    elif date_str == "tomorrow":
        start_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        end_date = start_date
    elif "-" in date_str:
        # Range format: DDMMYY-DDMMYY (e.g. 101225-060126)
        # Note: We replaced `_` with `-` as per user request implicit in "101225-060126"
        dates = date_str.split("-")
        if len(dates) == 2:
            try:
                # Validate both parts are formatted DDMMYY
                d1 = datetime.strptime(dates[0], "%d%m%y")
                d2 = datetime.strptime(dates[1], "%d%m%y")
                start_date = d1.strftime("%Y-%m-%d")
                end_date = d2.strftime("%Y-%m-%d")
            except ValueError:
                return None
    else:
        # Single date DDMMYY
        try:
            d = datetime.strptime(date_str, "%d%m%y")
            start_date = d.strftime("%Y-%m-%d")
            end_date = start_date
        except ValueError:
            return None

    if not start_date or not end_date:
        return None

    return {
        "type": req_type,
        "start_date": start_date,
        "end_date": end_date,
        "reason": reason,
    }


def handle_dayoff_command(ack: Ack, body: dict, client, command):
    ack()
    text = command.get("text", "").strip()
    user_id = command["user_id"]

    parsed = parse_command_text(text)

    if not parsed:
        open_request_modal(client, command["trigger_id"])
        return

    if parsed["type"] == "help":
        # Render help message
        help_text = (
            "*Dayoffy Command Help* ℹ️\n\n"
            "*Syntax:*\n"
            "`/offy <type> <date> <reason>`\n\n"
            "*Examples:*\n"
            "• Single Day: `/offy leave 101225 Sick leave`\n"
            "• Date Range: `/offy wfh 101225-121225 Remote work`\n"
            "• Shortcuts: `/offy leave today` or `/offy wfh tomorrow`\n\n"
            "• `type`: `leave` or `wfh`\n"
            "• `date`: `DDMMYY` or `DDMMYY-DDMMYY`\n"
            "• `reason`: Description of your request"
        )
        client.chat_postEphemeral(
            channel=command["channel_id"],
            user=user_id,
            text=help_text,
        )
        return

    req_type = parsed["type"]
    start_date = parsed["start_date"]
    end_date = parsed["end_date"]
    reason = parsed["reason"]

    # Calculate total days
    total_days = 0.0
    if req_type == "leave":
        total_days = validators.calculate_leave_days(start_date, end_date)
    else:  # wfh
        total_days = validators.calculate_wfh_days(start_date, end_date)

    # We need to construct a RequestModel
    db = DynamoDBService()
    ref_id = db.get_next_ref_id()

    # Simple Quick Create
    new_req = RequestModel(
        ref_id=ref_id,
        created_by=user_id,
        type=req_type,
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        reason=reason,
        meta_data=RequestMetaData(leave_type="full_day"),
    )

    # Validation / Overlap Check
    if db.check_overlap(user_id, start_date, end_date):
        client.chat_postEphemeral(
            channel=command["channel_id"],
            user=user_id,
            text=f"⚠️ You already have an approved request overlapping {start_date} to {end_date}.",
        )
        return

    # Create
    db.create_request(new_req)

    # Send DMs
    from app.services.slack_service import SlackService
    from app.ui.blocks import BlockBuilder

    slack = SlackService()

    # Employee DM
    msg_blocks = BlockBuilder.employee_confirmation(new_req.model_dump())
    emp_ts = slack.send_dm(user_id, "Request Created", msg_blocks)

    # Manager DM
    manager_id = settings.SLACK_MANAGER_ID or "U08U23U0G"
    # Fetch History
    history = db.get_user_history(user_id)
    mgr_blocks = BlockBuilder.manager_approval(new_req.model_dump(), history)
    mgr_ts = slack.send_dm(manager_id, "New Approval Request", mgr_blocks)

    # Update DB with refs
    db.update_message_refs(new_req.id, {"employee_dm": emp_ts, "manager_dm": mgr_ts})

    # Ack command
    success_msg = f"✅ Request {ref_id} created successfully!"
    if start_date != end_date:
        success_msg += f" ({start_date} to {end_date})"

    client.chat_postEphemeral(
        channel=command["channel_id"],
        user=user_id,
        text=success_msg,
    )
