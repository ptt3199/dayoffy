import json
import os
import uuid
from datetime import datetime

import boto3

# usage: python scripts/migrate_data.py path/to/legacy_dump.json


def convert_time_12_to_24(time_str):
    if not time_str:
        return None
    try:
        # Check if AM/PM
        if "M" in time_str.upper():
            return datetime.strptime(time_str, "%I:%M %p").strftime("%H:%M")
    except Exception:
        pass
    return time_str


def migrate(file_path):
    dynamodb = boto3.resource("dynamodb")  # Env vars must be set
    table = dynamodb.Table(os.environ.get("DYNAMODB_TABLE", "dayoffy_requests"))

    with open(file_path, "r") as f:
        data = json.load(f)

    with table.batch_writer() as batch:
        for item in data:
            # Map legacy fields
            new_item = {
                "id": str(uuid.uuid4()),
                "ref_id": f"LEGACY-{item.get('id', 'UNKNOWN')[:4]}",
                "created_by": item.get("user_id", item.get("created_by")),
                "type": item.get("type"),
                "status": item.get("status"),
                "start_date": item.get("start_date"),
                "end_date": item.get("end_date"),
                "total_days": float(item.get("total_days", 1)),
                "reason": item.get("reason", ""),
                "messages_refs": {},
                "sync_status": "pending",
                "created_at": item.get("created_at", datetime.utcnow().isoformat()),
                "updated_at": datetime.utcnow().isoformat(),
            }

            # Handle times
            meta = {}
            if item.get("times"):
                pass  # Convert logic here using helper
            new_item["meta_data"] = meta

            batch.put_item(Item=new_item)
            print(f"Migrated {new_item['ref_id']}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python migrate_data.py <json_file>")
    else:
        migrate(sys.argv[1])
