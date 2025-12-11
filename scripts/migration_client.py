import json
import sys

import requests

# usage: python scripts/migration_client.py path/to/legacy_dump.json [api_url] [api_key]


def migrate_client(file_path, api_url, api_key):
    print(f"Reading from {file_path}")
    print(f"Target API: {api_url}")

    with open(file_path, "r") as f:
        data = json.load(f)

    print(f"Found {len(data)} items.")

    headers = {"X-Migration-Key": api_key, "Content-Type": "application/json"}

    for i, item in enumerate(data):
        print(f"\n[{i + 1}/{len(data)}] Processing Request:")
        print(f"  User: {item.get('user_id') or item.get('created_by')}")
        print(f"  Type: {item.get('type')}")
        print(f"  Date: {item.get('start_date')} to {item.get('end_date')}")
        print(f"  Status: {item.get('status')}")

        choice = input("Migrate this item? (y/n/q): ").strip().lower()
        if choice == "q":
            print("Exiting.")
            sys.exit(0)
        if choice != "y":
            print("Skipped.")
            continue

        try:
            # Transform or pass as is? The API expects RequestModel-like fields or MigrationRequest fields
            # MigrationRequest map:
            # id, ref_id, created_by, type, status, start_date, end_date, total_days, reason, meta_data, created_at

            # Legacy dump might have different keys. Let's map commonly known keys.
            payload = {
                "id": item.get("id"),  # Optional, API will generate if missing
                "ref_id": item.get("ref_id")
                or f"LEGACY-{item.get('id', 'UNKNOWN')[:4]}",
                "created_by": item.get("user_id") or item.get("created_by"),
                "type": item.get("type"),
                "status": item.get("status"),
                "start_date": item.get("start_date"),
                "end_date": item.get("end_date"),
                "total_days": float(item.get("total_days", 0)),
                "reason": item.get("reason", ""),
                "created_at": item.get("created_at"),
                "meta_data": item.get("meta_data", {}),
            }

            # If times exists in legacy, move to meta_data?
            if "times" in item and item["times"]:
                payload["meta_data"]["times"] = item["times"]

            response = requests.post(
                f"{api_url}/api/migrate", json=payload, headers=headers
            )
            if response.status_code == 200:
                print(f"SUCCESS: {response.json()}")
            else:
                print(f"FAILED ({response.status_code}): {response.text}")

        except Exception as e:
            print(f"ERROR: {e}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(
            "Usage: python scripts/migration_client.py <json_file> <api_url> <api_key>"
        )
        print(
            "Example: python scripts/migration_client.py data.json http://localhost:8000 super-secret-key"
        )
    else:
        fpath = sys.argv[1]
        url = sys.argv[2]
        key = sys.argv[3]
        migrate_client(fpath, url, key)
