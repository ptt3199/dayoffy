from slack_bolt import App

from ..core import get_logger, settings
from ..services.dynamodb_service import DynamoDBService
from ..services.sheets_service import SheetsService
from ..services.slack_service import SlackService
from ..ui.blocks import BlockBuilder

logger = get_logger(__name__)


def register_actions(app: App):
    @app.action("approve_request")
    def handle_approve(ack, body, action):
        ack()
        req_id = action["value"]

        # Extract note from input block if present
        values = body.get("state", {}).get("values", {})
        note = None
        if "manager_note_block" in values:
            note = values["manager_note_block"]["manager_note"]["value"]

        process_action(req_id, "approved", note=note)

    @app.action("reject_request")
    def handle_reject(ack, body, action):
        ack()
        req_id = action["value"]
        process_action(req_id, "rejected")

    @app.action("cancel_request")
    def handle_cancel(ack, body, action):
        ack()
        req_id = action["value"]

        # Check if request is already past
        db = DynamoDBService()
        req = db.get_request(req_id)

        if req:
            from datetime import datetime

            today = datetime.now().date()
            end_date = datetime.strptime(req["end_date"], "%Y-%m-%d").date()

            if end_date < today:
                # Block cancellation
                slack = SlackService()
                channel_id = body.get("container", {}).get("channel_id")
                user_id = body.get("user", {}).get("id")
                if channel_id and user_id:
                    slack.post_ephemeral(
                        channel_id,
                        user_id,
                        "⚠️ You cannot cancel a request that has already passed.",
                    )
                return

        process_action(req_id, "cancelled")


def process_action(req_id, status, note=None):
    db = DynamoDBService()
    slack = SlackService()

    req = db.get_request(req_id)
    if not req:
        return  # Error?

    old_status = req["status"]
    if old_status == status:
        return  # Already done

    # Update DB
    db.update_status(req_id, status, manager_note=note)
    req["status"] = status  # Local update for UI rendering
    if note:
        req["manager_note"] = note

    logger.info(f"Processing action {status} for request {req_id} (was {old_status})")

    # Update Messages
    refs = req.get("message_refs", {})
    logger.info(f"Message refs: {refs}")

    # Helper to extract ts/channel from flexible ref types (dict, list, str)
    def extract_ref(ref):
        if not ref:
            return None, None
        if isinstance(ref, dict):
            return ref.get("ts"), ref.get("channel")
        elif isinstance(ref, list) and len(ref) >= 2:
            # Handle accidental tuple/list storage
            return ref[0], ref[1]
        elif isinstance(ref, str):
            # Legacy string storage (only ts)
            return ref, None
        return None, None

    # Manager DM
    if refs.get("manager_dm"):
        ts, channel_id = extract_ref(refs["manager_dm"])

        if channel_id and ts:
            # We need history to re-render
            history = db.get_user_history(req["created_by"])
            blocks = BlockBuilder.manager_approval(req, history)

            logger.info(f"Updating Manager DM: {channel_id}, {ts}")
            slack.update_message(channel_id, ts, "Status Update", blocks=blocks)

    # Employee DM
    if refs.get("employee_dm"):
        ts, channel_id = extract_ref(refs["employee_dm"])

        if channel_id and ts:
            blocks = BlockBuilder.employee_confirmation(req)
            logger.info(f"Updating Employee DM: {channel_id}, {ts}")
            slack.update_message(channel_id, ts, "Status Update", blocks=blocks)

    # Channel Post Update
    if refs.get("channel") and settings.SLACK_REPORT_CHANNEL_ID:
        ts, channel_id = extract_ref(refs["channel"])
        # Prefer stored channel_id, fallback to settings
        channel_id = channel_id or settings.SLACK_REPORT_CHANNEL_ID

        if ts:
            # Logic:
            # Pending -> Cancelled: Delete message
            if status == "cancelled" and old_status == "pending":
                logger.info(
                    f"Deleting Channel Post (Pending Cancelled): {channel_id}, {ts}"
                )
                slack.delete_message(channel_id, ts)
                # Should we remove from DB refs? Ideally yes to prevent future updates.
                # db.update_message_refs(req_id, {"channel": None}) # Optionally
            else:
                # Approved -> Cancelled: Update with strikethrough
                # Pending -> Approved: Update with Icon
                # Pending -> Rejected: Update with Strikethrough
                blocks = BlockBuilder.public_announcement(req)

                logger.info(f"Updating Channel Post: {channel_id}, {ts}")
                slack.update_message(
                    channel_id, ts, text=f"Request Update: {status}", blocks=blocks
                )

    elif status == "approved" and settings.SLACK_REPORT_CHANNEL_ID:
        # Fallback: Create new post if missing and approved
        logger.info("No channel ref found, posting new approval message")
        channel_id = settings.SLACK_REPORT_CHANNEL_ID
        blocks = BlockBuilder.public_announcement(req)
        ts, ch = slack.post_to_channel(
            channel_id, f"Request Approved for <@{req['created_by']}>", blocks
        )
        if ts and ch:
            db.update_message_refs(req_id, {"channel": {"ts": ts, "channel": ch}})

    # Sync to Google Sheets
    if status == "approved":
        logger.info(f"Syncing approved request {req_id} to Google Sheets")
        SheetsService.sync_request(req)
    elif status == "cancelled":
        # If it was previously approved (or we just want to be safe), clear it from sheets
        if old_status == "approved":
            logger.info(f"Removing cancelled request {req_id} from Google Sheets")
            SheetsService.delete_request(req)
