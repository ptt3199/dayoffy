class BlockBuilder:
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

        return blocks

    @staticmethod
    def public_announcement(request: dict):
        status = request.get("status", "pending")
        leave_emoji = "🏠" if request.get("type") == "wfh" else "🏖️"

        # Determine formatting based on status
        user_text = f"*<@{request.get('created_by')}>*"
        type_text = f"*{request.get('type').upper()}* {leave_emoji}"
        date_text = f"{request.get('start_date')} to {request.get('end_date')}"

        icon = "⏳"
        if status == "approved":
            icon = "✅"
        elif status == "rejected":
            icon = "❌"
            # Strikethrough for rejected
            user_text = f"~{user_text}~"
            type_text = f"~{type_text}~"
            date_text = f"~{date_text}~"
        elif status == "cancelled":
            icon = "🚫"
            # Strikethrough for cancelled
            user_text = f"~{user_text}~"
            type_text = f"~{type_text}~"
            date_text = f"~{date_text}~"

        blocks = [
            BlockBuilder.section(
                f"{icon} {user_text} requested {type_text}\n📅 {date_text}"
            ),
            # Explicitly hidden reason as per requirements
        ]
        return blocks
