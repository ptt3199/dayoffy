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
        request_type="leave", leave_type="full_day", time_range="morning"
    ):
        blocks = []

        # 1. Request Type (Radio)
        blocks.append(
            InputBlock(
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
        )

        # 2. Dynamic Content
        if request_type == "leave":
            # Leave Type (Radio)
            blocks.append(
                InputBlock(
                    block_id="leave_type_block",
                    label="Leave Duration",
                    dispatch_action=True,
                    element=RadioButtonsElement(
                        action_id="leave_type_changed",
                        options=[
                            Option(text="Full Day(s)", value="full_day"),
                            Option(text="Within a day (Hours)", value="hours"),
                        ],
                        initial_option=Option(text="Full Day(s)", value="full_day")
                        if leave_type == "full_day"
                        else Option(text="Within a day (Hours)", value="hours"),
                    ),
                )
            )

            if leave_type == "full_day":
                blocks.append(
                    InputBlock(
                        block_id="start_date_block",
                        label="Start Date",
                        element=DatePickerElement(action_id="start_date"),
                    )
                )
                blocks.append(
                    InputBlock(
                        block_id="end_date_block",
                        label="End Date",
                        element=DatePickerElement(action_id="end_date"),
                    )
                )
            else:  # hours
                blocks.append(
                    InputBlock(
                        block_id="leave_date_block",
                        label="Date",
                        element=DatePickerElement(action_id="leave_date"),
                    )
                )
                blocks.append(
                    InputBlock(
                        block_id="time_range_block",
                        label="Time Range",
                        dispatch_action=True,
                        element=StaticSelectElement(
                            action_id="time_range_changed",
                            options=[
                                Option(text="Morning (08:00 - 12:00)", value="morning"),
                                Option(
                                    text="Afternoon (13:00 - 17:00)", value="afternoon"
                                ),
                                Option(text="Custom", value="custom"),
                            ],
                            initial_option=Option(
                                text="Morning (08:00 - 12:00)", value="morning"
                            )
                            if time_range == "morning"
                            else Option(
                                text="Afternoon (13:00 - 17:00)", value="afternoon"
                            )
                            if time_range == "afternoon"
                            else Option(text="Custom", value="custom"),
                        ),
                    )
                )

                if time_range == "custom":
                    blocks.append(
                        InputBlock(
                            block_id="start_time_block",
                            label="Start Time",
                            element=TimePickerElement(action_id="start_time"),
                        )
                    )
                    blocks.append(
                        InputBlock(
                            block_id="end_time_block",
                            label="End Time",
                            element=TimePickerElement(action_id="end_time"),
                        )
                    )

        elif request_type == "wfh":
            blocks.append(
                InputBlock(
                    block_id="wfh_start_date_block",
                    label="Date From",
                    element=DatePickerElement(action_id="wfh_start_date"),
                )
            )
            blocks.append(
                InputBlock(
                    block_id="wfh_end_date_block",
                    label="Date To",
                    element=DatePickerElement(action_id="wfh_end_date"),
                )
            )

        # 3. Reason (Always)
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
            # We store state in private_metadata to persist across updates
            # Format: request_type|leave_type|time_range
            "private_metadata": f"{request_type}|{leave_type}|{time_range}",
        }
