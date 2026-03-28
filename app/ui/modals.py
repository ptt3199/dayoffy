from slack_sdk.models.blocks import (
    DatePickerElement,
    InputBlock,
    Option,
    PlainTextInputElement,
    RadioButtonsElement,
    StaticSelectElement,
    TimePickerElement,
)


class ModalBuilder:
    @staticmethod
    def get_request_modal(
        request_type="leave", duration_type="full_day", time_range="morning"
    ):
        # 1. Start with the "Request Type" selection
        blocks = [ModalBuilder._build_type_selector(request_type)]

        # 2. Both Leave and WFH now have duration options
        blocks.append(ModalBuilder._build_duration_selector(duration_type))

        # 3. Time details based on duration (and time range if hours)
        blocks.extend(ModalBuilder._build_time_details(duration_type, time_range))

        # 4. Reason (always)
        blocks.append(
            InputBlock(
                block_id="reason_block",
                label="Reason",
                element=PlainTextInputElement(action_id="reason_input", multiline=True),
            )
        )

        return {
            "type": "modal",
            "callback_id": "request_submission",
            "title": {"type": "plain_text", "text": "New Request"},
            "submit": {"type": "plain_text", "text": "Submit"},
            "blocks": [b.to_dict() for b in blocks],
            "private_metadata": f"{request_type}|{duration_type}|{time_range}",
        }

    @staticmethod
    def _build_type_selector(request_type):
        return InputBlock(
            block_id="request_type_block",
            label="Request Type",
            dispatch_action=True,
            element=RadioButtonsElement(
                action_id="request_type_changed",
                options=[
                    Option(text="Leave 🏖️", value="leave"),
                    Option(text="Work From Home 🏠", value="wfh"),
                ],
                initial_option=Option(text="Leave 🏖️", value="leave")
                if request_type == "leave"
                else Option(text="Work From Home 🏠", value="wfh"),
            ),
        )

    @staticmethod
    def _build_duration_selector(duration_type):
        return InputBlock(
            block_id="duration_type_block",
            label="Duration Type",
            dispatch_action=True,
            element=RadioButtonsElement(
                action_id="duration_type_changed",
                options=[
                    Option(text="Full Day(s)", value="full_day"),
                    Option(text="Within a day (Hours)", value="hours"),
                ],
                initial_option=Option(text="Full Day(s)", value="full_day")
                if duration_type == "full_day"
                else Option(text="Within a day (Hours)", value="hours"),
            ),
        )

    @staticmethod
    def _build_time_details(duration_type, time_range):
        if duration_type == "full_day":
            return [
                InputBlock(
                    block_id="start_date_block",
                    label="Start Date",
                    element=DatePickerElement(action_id="start_date"),
                ),
                InputBlock(
                    block_id="end_date_block",
                    label="End Date",
                    element=DatePickerElement(action_id="end_date"),
                ),
            ]

        # Hours logic
        blocks = [
            InputBlock(
                block_id="date_block",
                label="Date",
                element=DatePickerElement(action_id="datepicker_action"),
            ),
            InputBlock(
                block_id="time_range_block",
                label="Time Range",
                dispatch_action=True,
                element=StaticSelectElement(
                    action_id="time_range_changed",
                    options=[
                        Option(text="Morning (08:00 - 12:00)", value="morning"),
                        Option(text="Afternoon (13:00 - 17:00)", value="afternoon"),
                        Option(text="Custom", value="custom"),
                    ],
                    initial_option=Option(
                        text="Morning (08:00 - 12:00)", value="morning"
                    )
                    if time_range == "morning"
                    else Option(text="Afternoon (13:00 - 17:00)", value="afternoon")
                    if time_range == "afternoon"
                    else Option(text="Custom", value="custom"),
                ),
            ),
        ]

        if time_range == "custom":
            blocks.extend(
                [
                    InputBlock(
                        block_id="start_time_block",
                        label="Start Time",
                        element=TimePickerElement(action_id="start_time"),
                    ),
                    InputBlock(
                        block_id="end_time_block",
                        label="End Time",
                        element=TimePickerElement(action_id="end_time"),
                    ),
                ]
            )
        return blocks
