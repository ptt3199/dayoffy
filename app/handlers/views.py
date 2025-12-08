from slack_bolt import App

from app.core import validators
from app.core.config import settings
from app.models.request import RequestModel
from app.services.dynamodb_service import DynamoDBService
from app.services.slack_service import SlackService
from app.ui.blocks import BlockBuilder


def open_request_modal(client, trigger_id):
    client.views_open(
        trigger_id=trigger_id,
        view={
            "type": "modal",
            "callback_id": "request_submission",
            "title": {"type": "plain_text", "text": "New Request"},
            "submit": {"type": "plain_text", "text": "Submit"},
            "blocks": [
                {
                    "type": "input",
                    "block_id": "type_block",
                    "label": {"type": "plain_text", "text": "Type"},
                    "element": {
                        "type": "static_select",
                        "action_id": "type_select",
                        "options": [
                            {
                                "text": {"type": "plain_text", "text": "Leave 🏖️"},
                                "value": "leave",
                            },
                            {
                                "text": {"type": "plain_text", "text": "WFH 🏠"},
                                "value": "wfh",
                            },
                        ],
                        "initial_option": {
                            "text": {"type": "plain_text", "text": "Leave 🏖️"},
                            "value": "leave",
                        },
                    },
                },
                {
                    "type": "input",
                    "block_id": "date_block",
                    "label": {"type": "plain_text", "text": "Start Date"},
                    "element": {"type": "datepicker", "action_id": "start_date"},
                },
                {
                    "type": "input",
                    "block_id": "end_date_block",
                    "label": {"type": "plain_text", "text": "End Date"},
                    "element": {"type": "datepicker", "action_id": "end_date"},
                },
                {
                    "type": "input",
                    "block_id": "reason_block",
                    "label": {"type": "plain_text", "text": "Reason"},
                    "element": {
                        "type": "plain_text_input",
                        "action_id": "reason_input",
                        "multiline": True,
                    },
                },
            ],
        },
    )


def register_views(app: App):
    @app.view("request_submission")
    def handle_submission(ack, body, client, view, logger):
        values = view["state"]["values"]
        metadata = view["private_metadata"].split("|")
        # Metadata: request_type|leave_type|time_range
        # If older metadata format, handle gracefully?
        # But we control it via ModalBuilder so it should be consistent.

        req_type = metadata[0]
        leave_type = metadata[1] if len(metadata) > 1 else "full_day"
        time_range = metadata[2] if len(metadata) > 2 else "morning"

        # Initialize vars
        start_date = None
        end_date = None
        times = {}
        reason = values["reason_block"]["reason_input"]["value"]
        user_id = body["user"]["id"]
        errors = {}

        # 1. Extract & Validate Data
        if req_type == "leave":
            if leave_type == "full_day":
                start_date = values["start_date_block"]["start_date"]["selected_date"]
                end_date = values["end_date_block"]["end_date"]["selected_date"]

                # Validation
                # start_date and end_date are strings "YYYY-MM-DD" from datepicker
                if err := validators.validate_future_dates(start_date):
                    errors["start_date_block"] = err
                elif start_date > end_date:
                    errors["end_date_block"] = "End date must be after start date."

                # If checking weekend selection... Wait, user said "If Sat/Sun selected, allow but don't count".
                # So no error for selecting weekends.

            else:  # hours
                date_val = values["leave_date_block"]["leave_date"]["selected_date"]
                start_date = date_val
                end_date = date_val

                if err := validators.validate_future_dates(start_date):
                    errors["leave_date_block"] = err

                # Determine times
                if time_range == "morning":
                    times = {"start": "08:00", "end": "12:00"}
                elif time_range == "afternoon":
                    times = {"start": "13:00", "end": "17:00"}
                elif time_range == "custom":
                    t_start = values["start_time_block"]["start_time"]["selected_time"]
                    t_end = values["end_time_block"]["end_time"]["selected_time"]

                    if err := validators.validate_time_range(t_start, t_end):
                        errors["end_time_block"] = err
                        if "End time" not in err and "within" not in err:
                            # Try to attribute correctly or just put on end_time_block
                            pass

                    times = {"start": t_start, "end": t_end}

        elif req_type == "wfh":
            start_date = values["wfh_start_date_block"]["wfh_start_date"][
                "selected_date"
            ]
            end_date = values["wfh_end_date_block"]["wfh_end_date"]["selected_date"]

            if err := validators.validate_future_dates(start_date):
                errors["wfh_start_date_block"] = err
            elif start_date > end_date:
                errors["wfh_end_date_block"] = "End date must be after start date"

        if errors:
            ack(response_action="errors", errors=errors)
            return

        ack()

        # 2. Logic (DB & Notification)
        db = DynamoDBService()

        # Overlap Check
        if db.check_overlap(user_id, start_date, end_date):
            # TODO: Improve check_overlap to handle times/partial days?
            # Current check_overlap is date-based and strict.
            # Might block legitimate partial overlaps (e.g. Morning vs Afternoon).
            # For now, simplistic approach: warn user but allow? No, users asked for validation.
            # We should probably refine check_overlap later.
            # Send message for now.
            client.chat_postMessage(
                channel=user_id,
                text=f"⚠️ Request failed: You already have an approved request overlapping {start_date} to {end_date}.",
            )
            return

        # Calculate Duration
        total_days = 0.0

        if req_type == "leave":
            if leave_type == "full_day":
                total_days = validators.calculate_leave_days(start_date, end_date)
            elif leave_type == "hours":
                # If custom time >= 4 hours -> 0.5, else 0?
                # Or just 0.5 for Morning/Afternoon
                if time_range in ["morning", "afternoon"]:
                    total_days = 0.5
                elif time_range == "custom":
                    # H1:M1 to H2:M2
                    h1, m1 = map(int, times["start"].split(":"))
                    h2, m2 = map(int, times["end"].split(":"))
                    duration_hours = (h2 + m2 / 60) - (h1 + m1 / 60)
                    total_days = 0.5 if duration_hours >= 4 else 0.0  # Policy logic
        else:  # wfh
            total_days = validators.calculate_wfh_days(start_date, end_date)

        ref_id = db.get_next_ref_id()

        # Prepare Meta Data
        meta = {}
        if req_type == "leave":
            meta["leave_type"] = "full_day" if leave_type == "full_day" else time_range
            # Map "hours" choice to specific metadata
            # Actually generic leave_type in RequestMetaData is: full_day, morning, afternoon, custom
            if leave_type == "hours":
                meta["leave_type"] = time_range  # morning, afternoon, custom
        else:
            meta["leave_type"] = "full_day"  # WFH usually full day

        if times:
            meta["times"] = times

        try:
            new_req = RequestModel(
                ref_id=ref_id,
                created_by=user_id,
                type=req_type,
                start_date=start_date,
                end_date=end_date,
                total_days=total_days,
                reason=reason,
                meta_data=meta,
            )

            db.create_request(new_req)

            # Notifications
            slack = SlackService()

            # 1. Post to Channel (Public Announcement - No Reason)
            # Create a simplified public version of the request
            public_req = new_req.model_copy()
            public_req.reason = "Reason hidden for privacy"  # Or just empty string

            # Use dedicated method or just re-use blocks but filter?
            # Ideally BlockBuilder should have a method for public_announcement
            # For now, let's just make a simple text or block without reason.
            public_blocks = BlockBuilder.public_announcement(public_req.model_dump())

            channel_ts = None
            channel_ch = None
            if settings.SLACK_REPORT_CHANNEL_ID:
                try:
                    channel_ts, channel_ch = slack.post_to_channel(
                        settings.SLACK_REPORT_CHANNEL_ID,
                        f"New Request from <@{user_id}>",
                        public_blocks,
                    )
                except Exception as e:
                    logger.error(f"Failed to post to report channel: {e}")

            # 2. Employee DM (Confirmation)
            emp_blocks = BlockBuilder.employee_confirmation(new_req.model_dump())
            emp_ts, emp_ch = slack.send_dm(user_id, "Request Created", emp_blocks)

            # 3. Manager DM (Approval)
            manager_id = settings.SLACK_MANAGER_ID or "U08U23U0G"
            history = db.get_user_history(user_id)
            mgr_blocks = BlockBuilder.manager_approval(new_req.model_dump(), history)
            mgr_ts, mgr_ch = slack.send_dm(manager_id, "Approval Needed", mgr_blocks)

            # Update DB with refs
            # We store them as dicts which map to the SlackRef model structure
            refs = {}
            if emp_ts and emp_ch:
                refs["employee_dm"] = {"ts": emp_ts, "channel": emp_ch}
            if mgr_ts and mgr_ch:
                refs["manager_dm"] = {"ts": mgr_ts, "channel": mgr_ch}
            if channel_ts and channel_ch:
                refs["channel"] = {"ts": channel_ts, "channel": channel_ch}

            db.update_message_refs(new_req.id, refs)

            # Apps Script Sync
            from app.services.sheets_service import SheetsService

            print(
                f"DEBUG: SheetsService object is {SheetsService} ID: {id(SheetsService)}"
            )
            print(
                f"DEBUG: SheetsService.sync_request ID: {id(SheetsService.sync_request)}"
            )
            print(f"DEBUG: Calling sync_request with {new_req.model_dump()}")
            SheetsService.sync_request(new_req.model_dump())
            print("DEBUG: called sync_request")

        except Exception as e:
            print(f"DEBUG: Exception caught: {e}")
            logger.error(f"Failed to create request: {e}")
            client.chat_postMessage(
                channel=user_id, text="⚠️ Internal error creating request."
            )
