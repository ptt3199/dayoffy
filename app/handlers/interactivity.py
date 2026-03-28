from slack_bolt import App

from ..ui.modals import ModalBuilder


def register_interactivity(app: App):
    @app.action("request_type_changed")
    def handle_request_type(ack, body, client, action):
        ack()
        new_type = action["selected_option"]["value"]
        # Reset other states when main type changes
        view = ModalBuilder.get_request_modal(request_type=new_type)
        client.views_update(
            view_id=body["view"]["id"], hash=body["view"]["hash"], view=view
        )

    @app.action("duration_type_changed")
    def handle_duration_type(ack, body, client, action):
        ack()
        new_duration_type = action["selected_option"]["value"]
        # Extract existing state from metadata to preserve other fields if needed,
        # but for simplicity we reset time_range when switching duration types
        # Metadata format: request_type|duration_type|time_range
        metadata = body["view"]["private_metadata"].split("|")
        req_type = metadata[0]

        view = ModalBuilder.get_request_modal(
            request_type=req_type, duration_type=new_duration_type
        )
        client.views_update(
            view_id=body["view"]["id"], hash=body["view"]["hash"], view=view
        )

    @app.action("time_range_changed")
    def handle_time_range(ack, body, client, action):
        ack()
        new_range = action["selected_option"]["value"]
        metadata = body["view"]["private_metadata"].split("|")
        req_type = metadata[0]
        duration_type = metadata[1]

        view = ModalBuilder.get_request_modal(
            request_type=req_type, duration_type=duration_type, time_range=new_range
        )
        client.views_update(
            view_id=body["view"]["id"], hash=body["view"]["hash"], view=view
        )

    # We also need handlers for datepickers if we want to do something validation-wise dynamically,
    # but strictly for showing/hiding fields, the above are sufficient.
    # The user didn't ask for dynamic validation updates (e.g. error msg on date pick),
    # just UI structure changes.
    # However, to avoid "unhandled action" warnings in logs if they trigger actions (which they usually don't unless validation is set),
    # we can leave them. Block Kit datepickers usually don't dispatch actions unless configured to.
    # Our ModalBuilder uses default DatePickerElement which implies NO action dispatch by default unless specific parameters.
    # Actually, default `action_id` is present but `dispatch_action_config` is default off.
