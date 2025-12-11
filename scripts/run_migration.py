import json
import os
import sys

import requests

PAYLOAD_FILE = "data/migration_payload.json"
API_URL = "http://localhost:8000/api/v1/migration/migrate"
# Note: Ensure this key matches your server config or environment var settings.MIGRATION_API_KEY
# For this script we'll try to read from env or default to a known dev key if applicable,
# but user might need to set it.
MIGRATION_KEY = os.environ.get("MIGRATION_API_KEY", "your-secret-migration-key")


def run_migration():
    if not os.path.exists(PAYLOAD_FILE):
        print(f"Payload file {PAYLOAD_FILE} not found.")
        return

    with open(PAYLOAD_FILE, "r") as f:
        data = json.load(f)

    print(f"Found {len(data)} records to migrate.")

    success_count = 0
    fail_count = 0

    for i, record in enumerate(data):
        print(f"[{i + 1}/{len(data)}] Migrating {record.get('ref_id')}...", end=" ")

        try:
            headers = {
                "X-Migration-Key": MIGRATION_KEY,
                "Content-Type": "application/json",
            }
            response = requests.post(API_URL, json=record, headers=headers)

            if response.status_code == 200:
                print("SUCCESS")
                success_count += 1
            else:
                print(f"FAILED: {response.status_code} - {response.text}")
                fail_count += 1

        except Exception as e:
            print(f"ERROR: {e}")
            fail_count += 1

    print("\nMigration Complete.")
    print(f"Success: {success_count}")
    print(f"Failed: {fail_count}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--help":
        print("Usage: python scripts/run_migration.py")
        print("Ensure server is running and MIGRATION_API_KEY is allowed.")
        sys.exit(0)

    run_migration()
