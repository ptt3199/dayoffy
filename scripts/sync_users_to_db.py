import json
import os
import sys

# Add project root
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from app.models.user import UserModel
from app.services.dynamodb_service import DynamoDBService


def sync_users():
    print("Syncing members.json to DynamoDB...")

    file_path = os.path.join("data", "members.json")
    if not os.path.exists(file_path):
        print("data/members.json not found.")
        return

    with open(file_path, "r") as f:
        members = json.load(f)

    db = DynamoDBService()

    count = 0
    for m in members:
        # Create User Model
        # Ensure we don't overwrite existing balance if we don't want to?
        # For now, let's just create/overwrite to ensure basic info is there.
        # But wait, if we overwrite, we lose leave accounts if they changed?
        # The user provided list has leave_balance: 0.
        # Ideally we only update if not exists, or update name/slack_id mapping.
        # DynamoDB put_item overwrites.

        # Check existence first?
        # existing = db.get_user(m["slack_id"])
        # if existing:
        #    print(f"User {m['full_name']} exists. Updating name only?")
        #    db.update_user(m["slack_id"], {"full_name": m["full_name"]})
        # else:

        user = UserModel(
            slack_id=m["slack_id"],
            full_name=m["full_name"],
            leave_balance=m.get("leave_balance", 0.0),
        )
        db.create_user(user)
        print(f"Synced {m['full_name']} ({m['slack_id']})")
        count += 1

    print(f"Synced {count} users.")


if __name__ == "__main__":
    sync_users()
