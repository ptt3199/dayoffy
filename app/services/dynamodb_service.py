from datetime import datetime
from typing import List, Optional

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError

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

    def test_connection(self, timeout: int = 10) -> bool:
        """
        Test connection to DynamoDB by describing the main table.
        Returns True if successful, False otherwise.
        """
        import signal

        def timeout_handler(signum, frame):
            raise TimeoutError(f"Database connection timeout after {timeout} seconds")

        try:
            # Set timeout for connection test
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(timeout)

            # Try to describe the main table to verify connection
            self.table.load()
            # Also test user and checkin tables
            self.get_user_table().load()
            self.get_checkin_table().load()
            self.get_config_table().load()

            signal.alarm(0)  # Cancel the alarm
            return True
        except TimeoutError as e:
            signal.alarm(0)
            print(f"DynamoDB connection timeout: {e}")
            return False
        except (BotoCoreError, ClientError) as e:
            signal.alarm(0)
            print(f"DynamoDB connection failed: {e}")
            return False
        except Exception as e:
            signal.alarm(0)
            print(f"Unexpected error: {e}")
            return False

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

    def get_approved_requests(
        self, user_id: str, start_date: str, end_date: str
    ) -> List[dict]:
        """
        Fetch all APPROVED requests for a user that overlap with the given date range.
        """
        response = self.table.query(
            IndexName="GSI_UserDate",
            KeyConditionExpression=Key("created_by").eq(user_id)
            & Key("start_date").lte(end_date),
            FilterExpression=Attr("status").eq("approved")
            & Attr("end_date").gte(start_date),
        )
        return response.get("Items", [])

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

    def delete_request(self, request_id: str):
        self.table.delete_item(Key={"id": request_id})

    # --- User Management Methods ---
    def get_user_table(self):
        return self.dynamodb.Table(settings.DYNAMODB_USER_TABLE)

    def create_user(self, user_model):
        table = self.get_user_table()
        table.put_item(Item=user_model.to_dynamodb_item())

    def get_user(self, slack_id: str):
        table = self.get_user_table()
        response = table.get_item(Key={"slack_id": slack_id})
        return response.get("Item")

    def get_all_users(self):
        table = self.get_user_table()
        # Scan is expensive, but for < 100 users it's fine.
        response = table.scan()
        return response.get("Items", [])

    def update_user(self, slack_id: str, updates: dict):
        table = self.get_user_table()
        update_expr = "set "
        expr_attr_vals = {}
        expr_attr_names = {}

        parts = []
        for k, v in updates.items():
            parts.append(f"#{k} = :{k}")
            expr_attr_names[f"#{k}"] = k
            expr_attr_vals[f":{k}"] = v

        if not parts:
            return

        update_expr += ", ".join(parts)

        table.update_item(
            Key={"slack_id": slack_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_attr_names,
            ExpressionAttributeValues=expr_attr_vals,
        )

    def delete_user(self, slack_id: str):
        table = self.get_user_table()
        table.delete_item(Key={"slack_id": slack_id})

    # --- Check-in Analysis Methods ---

    def get_checkin_table(self):
        return self.dynamodb.Table(settings.DYNAMODB_CHECKIN_TABLE)

    def get_config_table(self):
        return self.dynamodb.Table(settings.DYNAMODB_CONFIG_TABLE)

    def batch_write_checkins(self, items: List[dict]):
        """
        Batch write check-in records.
        """
        table = self.get_checkin_table()
        with table.batch_writer() as batch:
            for item in items:
                batch.put_item(Item=item)

    def get_checkins(self, month: str) -> List[dict]:
        """
        Get all check-ins for a month.
        PK = MONTH#{month} (e.g. MONTH#2024-01)
        """
        table = self.get_checkin_table()
        response = table.query(KeyConditionExpression=Key("pk").eq(f"MONTH#{month}"))
        return response.get("Items", [])

    def delete_monthly_checkins(self, month: str):
        """
        Delete all check-ins for a given month.
        Used before re-ingesting data to ensure a clean state.
        """
        checkins = self.get_checkins(month)
        if not checkins:
            return

        table = self.get_checkin_table()
        with table.batch_writer() as batch:
            for item in checkins:
                batch.delete_item(Key={"pk": item["pk"], "sk": item["sk"]})

    def get_monthly_config(self, month: str) -> dict:
        """
        Get config for a month. PK = CONFIG#{month}
        """
        table = self.get_config_table()
        response = table.get_item(Key={"pk": f"CONFIG#{month}"})
        return response.get("Item", {})

    def update_monthly_config(self, month: str, updates: dict):
        """
        Update holidays etc.
        """
        table = self.get_config_table()
        update_expr = "set "
        expr_attr_vals = {}
        expr_attr_names = {}

        parts = []
        for k, v in updates.items():
            parts.append(f"#{k} = :{k}")
            expr_attr_names[f"#{k}"] = k
            expr_attr_vals[f":{k}"] = v

        # Always update updated_at
        parts.append("#ua = :ua")
        expr_attr_names["#ua"] = "updated_at"
        expr_attr_vals[":ua"] = datetime.utcnow().isoformat()

        update_expr += ", ".join(parts)

        table.update_item(
            Key={"pk": f"CONFIG#{month}"},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_attr_names,
            ExpressionAttributeValues=expr_attr_vals,
        )
