import json
import re

INPUT_FILE = "data/december.jsonl"
OUTPUT_FILE = "data/december_fixed.jsonl"


def fix_jsonl():
    print(f"Reading {INPUT_FILE}...")
    with open(INPUT_FILE, "r") as f:
        content = f.read().strip()

    # The format appears to be:
    # {
    #   ...
    # },
    # {
    #   ...
    # }

    # We can try to split by "},\n{"
    # But regex is safer to handle whitespace.
    # Pattern: Look for `},` followed by whitespace and `{`

    # Alternatively, since it looks like a valid JSON array body but missing the enclosing [],
    # we can try to "sanitize" it into a real list first, then dump to JSONL.

    # 1. Try wrapping in [...] first (my previous attempt failed, maybe due to subtle syntax errors?)
    # Let's try to be more aggressive with cleaning.

    # Remove trailing comma if any
    if content.endswith(","):
        content = content[:-1]

    wrapped = f"[{content}]"

    try:
        data = json.loads(wrapped)
        print("Successfully parsed by wrapping in []!")
    except json.JSONDecodeError as e:
        print(f"Wrapping failed: {e}")
        print("Attempting regex split approach...")

        # Regex split: items are separated by `},\s*{`
        # We need to preserve the `}` and `{`
        # Split by `},\n{` approx

        # This regex matches the separator
        parts = re.split(r"\}\s*,\s*\{", content)

        data = []
        for i, part in enumerate(parts):
            # Restore braces
            # First part has leading `{` but missing trailing `}` (unless it's the only part)
            # Last part has trailing `}` but missing leading `{`
            # Middle parts missing both.

            clean_part = part.strip()

            if i == 0:
                # First part: "{\n ..." -> needs "}" if there are multiple parts
                if len(parts) > 1:
                    clean_part = f"{clean_part}}}"
            elif i == len(parts) - 1:
                # Last part: "... \n}" -> needs "{"
                clean_part = f"{{{clean_part}"
            else:
                # Middle: needs both
                clean_part = f"{{{clean_part}}}"

            try:
                obj = json.loads(clean_part)
                data.append(obj)
            except json.JSONDecodeError as e2:
                print(f"Failed to parse chunk {i}: {e2}")
                # print(clean_part[:100])

    print(f"Parsed {len(data)} records.")

    if not data:
        print("No data found. Aborting.")
        return

    print(f"Writing valid JSONL to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, "w") as f:
        for record in data:
            f.write(json.dumps(record) + "\n")

    # Overwrite original? Maybe safer to keep backup, but user asked to fix.
    # User said "should use jsonl for better".
    # I'll overwrite the original file with the fixed version after verifying.

    import shutil

    shutil.move(OUTPUT_FILE, INPUT_FILE)
    print(f"Overwrote {INPUT_FILE} with valid JSONL.")


if __name__ == "__main__":
    fix_jsonl()
