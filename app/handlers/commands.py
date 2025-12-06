from datetime import datetime, timedelta
from slack_bolt import Ack
from app.ui.modals import ModalBuilder
from app.models.request import RequestModel
from app.services.dynamodb_service import DynamoDBService
from app.core.config import settings

# Simple argument parser: [type] [date] [reason]
# "leave tomorrow sick"
# "wfh 2023-10-25 fixing wifi"


def open_request_modal(client, trigger_id):
    client.views_open(trigger_id=trigger_id, view=ModalBuilder.get_request_modal())


def handle_dayoff_command(ack: Ack, body: dict, client, command):
    ack()
    text = command.get("text", "").strip()
    user_id = command["user_id"]

    if not text:
        open_request_modal(client, command["trigger_id"])
        return

    # Attempt to parse
    # Regex for pulling out type and date is hard without NLP.
    # Simple heuristic:
    # 1. First word: leave/wfh?
    # 2. Second word: "today", "tomorrow", or YYYY-MM-DD?
    # 3. Rest: Reason

    parts = text.split()
    if len(parts) < 2:
        # Ambiguous, fallback to modal but maybe prepopulate logic later?
        # For now just open modal
        open_request_modal(client, command["trigger_id"])
        return

    req_type = parts[0].lower()
    date_str = parts[1].lower()
    reason = " ".join(parts[2:]) if len(parts) > 2 else "No reason provided"

    if req_type not in ["leave", "wfh"]:
        open_request_modal(client, command["trigger_id"])
        return

    # Date parsing
    target_date = None
    if date_str == "today":
        target_date = datetime.now().strftime("%Y-%m-%d")
    elif date_str == "tomorrow":
        target_date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        # Try parse ISO
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            target_date = date_str
        except ValueError:
            pass

    if not target_date:
        # Failed to parse date -> Modal
        open_request_modal(client, command["trigger_id"])
        return

    # If successful, create request immediately
    # We reuse logic from `views.py` but we need to abstract it.
    # Let's import the specific service function

    # We need to construct a RequestModel
    db = DynamoDBService()
    ref_id = db.get_next_ref_id()  # We should move this logic

    # Simple Quick Create = Full Date
    new_req = RequestModel(
        ref_id=ref_id,
        created_by=user_id,
        type=req_type,
        start_date=target_date,
        end_date=target_date,
        total_days=1.0,
        reason=reason,
        meta_data={"leave_type": "full_day"},
    )

    # Validation / Overlap Check
    if db.check_overlap(user_id, target_date, target_date):
        client.chat_postEphemeral(
            channel=command["channel_id"],
            user=user_id,
            text="⚠️ You already have an approved request for this date.",
        )
        return

    # Create
    db.create_request(new_req)

    # Notify (We need to wire up the SlackService or just use client here?)
    # Ideally use SlackService, but we receive `client` from Bolt.
    # Let's stick to Bolt `client` for handler context or use service.
    # Service uses its own WebClient initialized with Bot Token. Bolt client does too.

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
    client.chat_postEphemeral(
        channel=command["channel_id"],
        user=user_id,
        text=f"✅ Request {ref_id} created successfully!",
    )
