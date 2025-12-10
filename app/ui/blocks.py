class BlockBuilder:
    @staticmethod
    def _format_date(date_str: str) -> str:
        from datetime import datetime

        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            # Format: Tuesday, December 9
            return f"{dt.strftime('%A')}, {dt.strftime('%B')} {dt.day}"
        except ValueError:
            return date_str

    @staticmethod
    def header(text: str):
        return {"type": "header", "text": {"type": "plain_text", "text": text}}

    @staticmethod
    def section(text: str):
        return {"type": "section", "text": {"type": "mrkdwn", "text": text}}

    @staticmethod
    def actions(elements: list):
        return {"type": "actions", "elements": elements}

    @staticmethod
    def button(text: str, action_id: str, value: str, style: str = None):
        btn = {
            "type": "button",
            "text": {"type": "plain_text", "text": text},
            "action_id": action_id,
            "value": value,
        }
        if style:
            btn["style"] = style
        return btn

    @staticmethod
    def context(text: str):
        return {"type": "context", "elements": [{"type": "mrkdwn", "text": text}]}

    @staticmethod
    def divider():
        return {"type": "divider"}

    @staticmethod
    def manager_approval(request: dict, history: list = None):
        status_icon = {
            "approved": "✅",
            "rejected": "❌",
            "pending": "⏳",
            "cancelled": "🚫",
        }.get(request.get("status"), "❓")
        leave_emoji = "🏠" if request.get("type") == "wfh" else "🏖️"

        blocks = [
            BlockBuilder.header(f"New Request: {request.get('ref_id')}"),
            BlockBuilder.section(
                f"*<@{request.get('created_by')}>* requests *{request.get('type').upper()}* {leave_emoji}"
            ),
            BlockBuilder.section(
                f"*Dates:* {request.get('start_date')} to {request.get('end_date')} ({request.get('total_days')} days)\n*Reason:* {request.get('reason')}"
            ),
        ]

        # History
        if history:
            history_text = "*Recent History:*\n"
            for h in history:
                if h.get("status") not in ["approved", "rejected"]:
                    continue
                h_emoji = "🏠" if h.get("type") == "wfh" else "🏖️"
                history_text += f"• {h.get('start_date')}: {h_emoji} ({h.get('total_days')}d) - {h.get('status')}\n"
            blocks.append(BlockBuilder.section(history_text))

        # Actions if pending
        if request.get("status") == "pending":
            blocks.append(
                {
                    "type": "input",
                    "block_id": "manager_note_block",
                    "optional": True,
                    "label": {"type": "plain_text", "text": "Manager Note (Optional)"},
                    "element": {
                        "type": "plain_text_input",
                        "action_id": "manager_note",
                        "multiline": True,
                    },
                }
            )
            blocks.append(
                BlockBuilder.actions(
                    [
                        BlockBuilder.button(
                            "Approve", "approve_request", request.get("id"), "primary"
                        ),
                        BlockBuilder.button(
                            "Reject", "reject_request", request.get("id"), "danger"
                        ),
                    ]
                )
            )
        else:
            blocks.append(
                BlockBuilder.context(
                    f"Processed: *{request.get('status').upper()}* {status_icon}"
                )
            )

        blocks.append(BlockBuilder.divider())
        return blocks

    @staticmethod
    def employee_confirmation(request: dict):
        status_icon = {
            "approved": "✅",
            "rejected": "❌",
            "pending": "⏳",
            "cancelled": "🚫",
        }.get(request.get("status"), "❓")
        blocks = [
            BlockBuilder.header(f"Request {request.get('ref_id')}"),
            BlockBuilder.section(
                f"*Status:* {status_icon} {request.get('status').title()}"
            ),
            BlockBuilder.section(
                f"*Dates:* {request.get('start_date')} to {request.get('end_date')}\n*Reason:* {request.get('reason')}"
            ),
        ]

        if request.get("manager_note"):
            blocks.append(
                BlockBuilder.section(f"*Manager Note:* {request.get('manager_note')}")
            )

        if request.get("status") in ["pending", "approved"]:
            blocks.append(
                BlockBuilder.actions(
                    [
                        BlockBuilder.button(
                            "Cancel Request",
                            "cancel_request",
                            request.get("id"),
                            "danger",
                        )
                    ]
                )
            )

        blocks.append(BlockBuilder.divider())
        return blocks

    @staticmethod
    def public_announcement(request: dict):
        status = request.get("status", "pending")
        req_type = request.get("type")
        start = request.get("start_date")
        end = request.get("end_date")
        meta = request.get("meta_data", {})
        leave_type = meta.get("leave_type", "full_day")

        # Icons and Styles
        icon = ""

        if status == "approved":
            icon = "✅"
        elif status == "rejected":
            icon = "❌"
        elif status == "cancelled":
            icon = "🚫"

        # Construction logic based on Status
        if status == "pending":
            # Intention
            intro = "Hello team! 👋"

            if req_type == "wfh":
                action_text = "requests to *work from home* 🏠"
            else:
                action_text = "requests *annual leave* 🏖️"

            suffix = " (Pending Approval ⏳)"

        else:
            # Confirmation (Approved/Rejected/Cancelled)
            # If rejected/cancelled, we show the "Confirmed" intent but struck through?
            # Or do we strike through the "Request"?
            # User feedback implies "Pending" is special. "After approval, update the message."

            # If it WAS pending and gets Rejected, strictly speaking it was a Request that was Rejected.
            # If it WAS Approved and gets Cancelled, it was a "Will be" that is now Cancelled.

            # Simpler approach:
            # Approved: "Please be informed that X will be..."
            # Rejected/Cancelled: Strike through the "Will be" format if it was previously approved,
            # or Strike through "Requests to" if it was pending?
            # To be safe and consistent, let's stick to the "Will be" format for the "History" record of what *would have happened*
            # OR we just use the "Request" format for Rejected.

            # Let's try to be smart:
            # If Approved: "Please be informed... will be..."
            # If Rejected (from Pending): "~Requests to...~ ❌"
            # If Cancelled (from Pending): "~Requests to...~ 🚫"
            # If Cancelled (from Approved): "~Please be informed... will be...~ 🚫" -> This logic requires knowing previous state which block builder doesn't have easily (req has 'status' only).

            # Compromise:
            # Approved: "Please be informed... will be..."
            # Pending: "Requests to..."
            # Rejected/Cancelled: Use "Requests to..." format but struck through, as it's the most neutral "This didn't happen".

            if status == "approved":
                intro = "Hello team! 👋\nPlease be informed that"
                if req_type == "wfh":
                    action_text = "will be *working from home* 🏠"
                else:
                    action_text = "will be *on annual leave* 🏖️"
                suffix = ""
            else:
                # Rejected / Cancelled
                intro = "Hello team! 👋"
                if req_type == "wfh":
                    action_text = "requested to *work from home* 🏠"
                else:
                    action_text = "requested *annual leave* 🏖️"
                suffix = ""

        # Date Text logic
        fmt_start = BlockBuilder._format_date(start)
        fmt_end = BlockBuilder._format_date(end)

        if start == end:
            # Single Day
            date_text = f"on *{fmt_start}*"
            if leave_type == "morning":
                date_text = f"in the *morning* of *{fmt_start}*"
            elif leave_type == "afternoon":
                date_text = f"in the *afternoon* of *{fmt_start}*"
        else:
            # Multi Day
            date_text = f"from *{fmt_start}* to *{fmt_end}*"

        # Construct Message
        user_ref = f"<@{request.get('created_by')}>"

        # Apply Strikethrough if needed
        if status in ["rejected", "cancelled"]:
            user_ref = f"~{user_ref}~"
            action_text = f"~{action_text}~"
            date_text = f"~{date_text}~"
            intro = f"~{intro}~"
            # And add the status icon at the end or begin?
            suffix = f" {icon}"

        message = f"{intro} {user_ref} {action_text} {date_text}{suffix}."

        # If pending, keeping it clean.
        # If approved, distinct.

        blocks = [BlockBuilder.section(message)]
        return blocks
