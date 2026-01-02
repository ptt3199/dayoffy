#!/usr/bin/env python3
import hashlib
import sys


def generate_hash():
    if len(sys.argv) > 1:
        password = sys.argv[1]
    else:
        print("Usage: ./scripts/generate_hash.py <password>")
        sys.exit(1)

    hashed = hashlib.sha256(password.encode()).hexdigest()
    print(f"Hash: {hashed}")
    print("\nCopy the hash above and set it as ADMIN_PASSWORD_HASH in your .env file.")


if __name__ == "__main__":
    generate_hash()
