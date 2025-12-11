import json
import os

INPUT_FILE = "data/december.jsonl"
OUTPUT_FILE = "data/migration_payload.json"


def transform_record(record):
    """
    Transforms a single legacy record into the new format.
    """

    # Basic mapping
    new_record = {
        "ref_id": record.get("id"),
        "created_by": record.get("created_by"),
        "type": record.get("type"),
        "status": record.get("status"),
        "start_date": record.get("start_date"),
        "end_date": record.get("end_date"),
        "total_days": float(record.get("day_count", 0)),
        "reason": record.get("reason", ""),
        "created_at": record.get("created_at"),
        "meta_data": {},
    }

    # Handle Partial Days / Times
    is_partial = record.get("is_partial_day", False)
    time_period = record.get("time_period")  # morning, afternoon, custom

    if is_partial:
        if time_period in ["morning", "afternoon"]:
            new_record["leave_time"] = time_period
            # Force 0.5 for half day if total_days is 0 or missing
            if new_record["total_days"] <= 0.0:
                new_record["total_days"] = 0.5

        elif time_period == "custom":
            start_time = record.get("start_time", "")
            end_time = record.get("end_time", "")

            # Check for standard morning/afternoon slots
            if start_time == "08:00" and end_time == "12:00":
                new_record["leave_time"] = "morning"
                new_record["total_days"] = 0.5
            elif start_time == "13:00" and end_time == "17:00":
                new_record["leave_time"] = "afternoon"
                new_record["total_days"] = 0.5
            else:
                new_record["meta_data"]["leave_type"] = "custom"
                new_record["meta_data"]["times"] = {
                    "start": start_time,
                    "end": end_time,
                }

                # Calculate total_days if 0
                if new_record["total_days"] <= 0.0:
                    try:
                        sh, sm = map(int, start_time.split(":"))
                        eh, em = map(int, end_time.split(":"))
                        duration_hours = (eh + em / 60) - (sh + sm / 60)
                        # Assume 8 hour work day?
                        new_record["total_days"] = round(duration_hours / 8.0, 2)
                    except Exception:
                        pass

    return new_record


def load_data(filepath):
    """
    Loads data from the file. Handles:
    1. Standard JSON array [...]
    2. Comma-separated objects (invalid JSON) -> wraps in [...]
    3. JSONL (one object per line)
    """
    with open(filepath, "r") as f:
        content = f.read().strip()

    # 1. Try standard JSON
    try:
        data = json.loads(content)
        if isinstance(data, list):
            return data
        return [data]  # Single object
    except json.JSONDecodeError:
        pass

    # 2. Try wrapping in [] (Comma separated objects)
    try:
        # Check for trailing comma which breaks [obj, obj,]
        cleaned_content = content
        if cleaned_content.endswith(","):
            cleaned_content = cleaned_content[:-1]

        data = json.loads(f"[{cleaned_content}]")
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass

    # 3. Try parsing as JSONL (one object per line) - strict
    # This is fallback for actual JSONL files, but our file is pretty-printed so this loop will fail usually.
    data = []
    lines = content.split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.endswith(","):
            line = line[:-1]
        try:
            data.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # Ignore lines that aren't full objects

    if not data:
        # If all else fails, manual chunking?
        # But method 2 should cover the "obj, obj" case.
        print("Failed to parse data with all methods.")

    return data


def main():
    print(f"Reading from {INPUT_FILE}...")
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found.")
        return

    raw_data = load_data(INPUT_FILE)
    print(f"Loaded {len(raw_data)} records.")

    transformed_data = []
    for item in raw_data:
        try:
            transformed = transform_record(item)
            transformed_data.append(transformed)
        except Exception as e:
            print(f"Error transforming record {item.get('id')}: {e}")

    print(f"Transformed {len(transformed_data)} records.")

    with open(OUTPUT_FILE, "w") as f:
        json.dump(transformed_data, f, indent=2)

    print(f"Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
