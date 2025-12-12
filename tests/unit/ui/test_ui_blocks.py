import pytest

from app.ui.blocks import BlockBuilder

# ---------------------------------------------------------------------------- #
#                               HELPER FIXTURES                                #
# ---------------------------------------------------------------------------- #


@pytest.fixture
def base_request():
    return {
        "id": "req-123",
        "ref_id": "REQ-001",
        "created_by": "U12345",
        "type": "leave",
        "status": "pending",
        "start_date": "2025-12-08",
        "end_date": "2025-12-08",
        "total_days": 1.0,
        "reason": "Test reason",
        "meta_data": {"leave_type": "full_day"},
    }


# ---------------------------------------------------------------------------- #
#                            PUBLIC ANNOUNCEMENT TESTS                         #
# ---------------------------------------------------------------------------- #


def test_announcement_pending_leave_intention(base_request):
    """Verify pending leave uses 'requests annual leave' format."""
    blocks = BlockBuilder.public_announcement(base_request)
    text = blocks[0]["text"]["text"]

    assert "requests *annual leave*" in text
    assert "(Pending Approval ⏳)" in text
    assert "Monday, December 8" in text  # Weekday check


def test_announcement_pending_wfh_intention(base_request):
    """Verify pending WFH uses 'requests to work from home' format."""
    base_request["type"] = "wfh"
    blocks = BlockBuilder.public_announcement(base_request)
    text = blocks[0]["text"]["text"]

    assert "requests to *work from home*" in text
    assert "(Pending Approval ⏳)" in text


def test_announcement_approved_confirmation(base_request):
    """Verify approved request uses polite 'Please be informed' format."""
    base_request["status"] = "approved"
    blocks = BlockBuilder.public_announcement(base_request)
    text = blocks[0]["text"]["text"]

    assert "Please be informed that" in text
    assert "will be *on annual leave*" in text
    assert "Pending Approval" not in text
    assert "✅" not in text  # We removed the big icon prefix for approved


def test_announcement_rejected_strikethrough(base_request):
    """Verify rejected request uses strikethrough."""
    base_request["status"] = "rejected"
    blocks = BlockBuilder.public_announcement(base_request)
    text = blocks[0]["text"]["text"]

    assert "~<@U12345>~" in text
    assert "~requested *annual leave* 🏖️~" in text
    assert "❌" in text


def test_announcement_date_formatting(base_request):
    """Verify date formatting logic (Single vs Multi vs Partial)."""
    # Single Full Day
    blocks = BlockBuilder.public_announcement(base_request)
    assert "on *Monday, December 8*" in blocks[0]["text"]["text"]

    # Morning
    base_request["meta_data"]["leave_type"] = "morning"
    blocks = BlockBuilder.public_announcement(base_request)
    assert "in the *morning* of *Monday, December 8*" in blocks[0]["text"]["text"]

    # Multi Day
    base_request["end_date"] = "2025-12-10"
    base_request["meta_data"]["leave_type"] = "full_day"
    blocks = BlockBuilder.public_announcement(base_request)
    assert (
        "from *Monday, December 8* to *Wednesday, December 10*"
        in blocks[0]["text"]["text"]
    )


# ---------------------------------------------------------------------------- #
#                            MANAGER APPROVAL TESTS                            #
# ---------------------------------------------------------------------------- #


def test_manager_approval_history_filtering(base_request):
    """Verify history only shows approved/rejected items."""
    history = [
        {
            "status": "approved",
            "start_date": "2025-01-01",
            "type": "leave",
            "total_days": 1,
        },
        {
            "status": "rejected",
            "start_date": "2025-01-02",
            "type": "wfh",
            "total_days": 1,
        },
        {
            "status": "cancelled",
            "start_date": "2025-01-03",
            "type": "leave",
            "total_days": 1,
        },
        {
            "status": "pending",
            "start_date": "2025-01-04",
            "type": "leave",
            "total_days": 1,
        },
    ]

    blocks = BlockBuilder.manager_approval(base_request, history)

    # Find history section
    history_block = next(
        (b for b in blocks if "Recent History" in b.get("text", {}).get("text", "")),
        None,
    )
    assert history_block is not None

    text = history_block["text"]["text"]
    assert "2025-01-01" in text  # Approved
    assert "2025-01-02" in text  # Rejected
    assert "2025-01-03" not in text  # Cancelled
    assert "2025-01-04" not in text  # Pending


def test_manager_approval_divider(base_request):
    """Verify divider is present at the end."""
    blocks = BlockBuilder.manager_approval(base_request)
    assert blocks[-1]["type"] == "divider"


# ---------------------------------------------------------------------------- #
#                          EMPLOYEE CONFIRMATION TESTS                         #
# ---------------------------------------------------------------------------- #


def test_employee_confirmation_divider(base_request):
    """Verify divider is present at the end."""
    blocks = BlockBuilder.employee_confirmation(base_request)
    assert blocks[-1]["type"] == "divider"
