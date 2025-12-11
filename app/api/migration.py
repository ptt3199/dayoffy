from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from ..core import get_logger, settings
from ..models import RequestModel
from ..services.dynamodb_service import DynamoDBService
from ..services.sheets_service import SheetsService

router = APIRouter()
logger = get_logger(__name__)


class MigrationRequest(BaseModel):
    # Flexible model to accept legacy data or prepared data
    # We'll map it to RequestModel
    id: Optional[str] = None
    ref_id: Optional[str] = None
    created_by: str
    type: str  # leave / wfh
    status: str
    start_date: str
    end_date: str
    total_days: float = 1.0
    reason: Optional[str] = ""
    leave_time: Optional[str] = None  # morning / afternoon
    meta_data: Optional[Dict[str, Any]] = {}
    created_at: Optional[str] = None


def verify_api_key(x_migration_key: Optional[str] = Header(None)):
    if not settings.MIGRATION_API_KEY:
        raise HTTPException(
            status_code=500, detail="Migration API Key not configured on server"
        )
    if x_migration_key != settings.MIGRATION_API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return x_migration_key


@router.post("/migrate", dependencies=[Depends(verify_api_key)])
async def migrate_request(data: MigrationRequest):
    logger.info(
        f"Received migration request for user {data.created_by} ({data.ref_id or data.id})"
    )

    # 1. Convert to Domain Model
    # Ensure ID is present if we want to preserve it, or generate new if None
    import uuid

    req_id = data.id or data.ref_id or str(uuid.uuid4())

    # Update meta_data if leave_time is provided
    final_meta = (data.meta_data or {}).copy()
    if data.leave_time:
        final_meta["leave_type"] = data.leave_time

    logger.info(f"Migration Meta for {req_id}: {final_meta}")

    request_model = RequestModel(
        id=req_id,
        ref_id=data.ref_id or "MIG-UNKNOWN",
        created_by=data.created_by,
        type=data.type,
        status=data.status,
        start_date=data.start_date,
        end_date=data.end_date,
        total_days=data.total_days,
        reason=data.reason or "",
        meta_data=final_meta,
        message_refs={},  # Clear for migration, or pass if needed
        sync_status="pending",
        created_at=data.created_at or datetime.utcnow().isoformat(),
        updated_at=datetime.utcnow().isoformat(),
    )

    # 2. Write to DynamoDB
    db_service = DynamoDBService()
    try:
        # We use put_item to overwrite if exists (migration behavior)
        db_service.create_request(request_model)
    except Exception as e:
        logger.error(f"DynamoDB Error: {e}")
        raise HTTPException(status_code=500, detail=f"Database write failed: {str(e)}")

    # 3. Sync to Sheets
    # Only if status is approved? Usually yes.
    if request_model.status == "approved":
        try:
            # Re-read as dict for sync_request (it expects dict usually? Let's check SheetsService)
            # SheetsService.sync_request expects dict
            SheetsService.sync_request(request_model.model_dump())
            db_service.update_sync_status(req_id, "synced")
        except Exception as e:
            logger.error(f"Sheet Sync Error: {e}")
            # We don't fail the request if sheet fails, but we might want to signal it
            return {
                "status": "partial_success",
                "detail": "Saved to DB but Sheet sync failed",
                "id": req_id,
            }

    return {"status": "success", "id": req_id}
