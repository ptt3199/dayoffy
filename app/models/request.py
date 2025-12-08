import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class RequestMetaData(BaseModel):
    leave_type: Literal["full_day", "morning", "afternoon", "custom"] = "full_day"
    times: dict[str, str] = Field(
        default_factory=dict
    )  # {"start": "09:00", "end": "12:00"}


class SlackRef(BaseModel):
    ts: str
    channel: str


class MessageRefs(BaseModel):
    employee_dm: Optional[SlackRef] = None
    manager_dm: Optional[SlackRef] = None
    channel: Optional[SlackRef] = None


class RequestModel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    ref_id: str
    created_by: str
    manager_id: Optional[str] = None
    type: Literal["leave", "wfh"]
    status: Literal["pending", "approved", "rejected", "cancelled"] = "pending"
    start_date: str  # YYYY-MM-DD
    end_date: str  # YYYY-MM-DD
    total_days: float
    reason: str
    meta_data: RequestMetaData = Field(default_factory=RequestMetaData)
    message_refs: MessageRefs = Field(default_factory=MessageRefs)
    sync_status: Literal["pending", "synced", "failed"] = "pending"
    manager_note: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now().isoformat())

    def to_dynamodb_item(self):
        # Convert Pydantic model to a dict, handling nested models
        item = self.model_dump()
        # Convert float to Decimal for DynamoDB
        from decimal import Decimal

        # Recursively convert floats to Decimal if needed, but for now we know total_days is the main one
        if isinstance(item.get("total_days"), float):
            item["total_days"] = Decimal(str(item["total_days"]))
        return item
