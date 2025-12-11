from datetime import datetime
from typing import List, Optional

import boto3
from boto3.dynamodb.conditions import Attr, Key

from ..core import settings
from ..models import RequestModel


class DynamoDBService:
    def __init__(self):
        self.dynamodb = boto3.resource(
            "dynamodb",
            region_name=settings.AWS_DEFAULT_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            endpoint_url=settings.DYNAMODB_ENDPOINT,
        )
        self.table = self.dynamodb.Table(settings.DYNAMODB_TABLE)

    def create_request(self, request: RequestModel):
        item = request.to_dynamodb_item()
        # Boto3 requires Decimal for floats. Pydantic gives us float.
        # Simple hack: relying on boto3 implicit conversion or handle explicitly if needed.
        # The Table resource usually handles float -> Decimal conversion.
        self.table.put_item(Item=item)
        return request

    def get_request(self, request_id: str) -> Optional[dict]:
        response = self.table.get_item(Key={"id": request_id})
        return response.get("Item")

    def update_status(self, request_id: str, status: str, manager_note: str = None):
        update_expr = "set #s = :s, updated_at = :u"
        expr_attr_vals = {
            ":s": status,
            ":u": datetime.utcnow().isoformat(),
        }

        if manager_note:
            update_expr += ", manager_note = :n"
            expr_attr_vals[":n"] = manager_note

        self.table.update_item(
            Key={"id": request_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues=expr_attr_vals,
        )

    def update_message_refs(self, request_id: str, refs: dict):
        # Update nested map message_refs
        # This can be tricky with partial updates, we might overwrite.
        # Better to fetch, merge, put or use specific SET expressions for keys.
        # For simplicity, we might just update the whole map or specific fields if we know them.

        # Construct update expression dynamically or simpler:
        expr_parts = []
        values = {}
        names = {}

        for k, v in refs.items():
            if v:
                key_placeholder = f"#{k}"
                val_placeholder = f":{k}"
                expr_parts.append(f"message_refs.{key_placeholder} = {val_placeholder}")
                names[key_placeholder] = k
                values[val_placeholder] = v

        if not expr_parts:
            return

        self.table.update_item(
            Key={"id": request_id},
            UpdateExpression="SET " + ", ".join(expr_parts),
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
        )

    def get_user_history(self, user_id: str, limit: int = 5) -> List[dict]:
        response = self.table.query(
            IndexName="GSI_UserDate",
            KeyConditionExpression=Key("created_by").eq(user_id),
            ScanIndexForward=False,  # Descending order (newest first)
            Limit=limit,
        )
        return response.get("Items", [])

    def check_overlap(self, user_id: str, start_date: str, end_date: str) -> bool:
        # Check if any APPROVED request overlaps.
        # Overlap logic: (StartA <= EndB) and (EndA >= StartB)
        # Since we have start_date as sort key, we can try to narrow down.
        # But FilterExpression is easier for range checks on GSI if data volume strictly for one user is small.

        response = self.table.query(
            IndexName="GSI_UserDate",
            KeyConditionExpression=Key("created_by").eq(user_id)
            & Key("start_date").lte(end_date),
            FilterExpression=Attr("status").eq("approved")
            & Attr("end_date").gte(start_date),
        )
        return len(response.get("Items", [])) > 0

    def get_next_ref_id(self) -> str:
        # Simple random generation or counter.
        # For a truly sequential ID in distributed system, we need a separate counter table.
        # For MVP, we use random 4 chars or UUID part.
        import random
        import string

        chars = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
        return f"OFF-{chars}"

    def update_sync_status(self, request_id: str, sync_status: str):
        self.table.update_item(
            Key={"id": request_id},
            UpdateExpression="set sync_status = :s, updated_at = :u",
            ExpressionAttributeValues={
                ":s": sync_status,
                ":u": datetime.utcnow().isoformat(),
            },
        )
