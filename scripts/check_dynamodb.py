#!/usr/bin/env python3
"""
Check if DynamoDB table and GSI exist
"""

import boto3

from app.core.config import settings


def check_table():
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=settings.AWS_DEFAULT_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        endpoint_url=settings.DYNAMODB_ENDPOINT,
    )

    try:
        table = dynamodb.Table(settings.DYNAMODB_TABLE)
        table.load()  # This will raise exception if table doesn't exist

        print(f"✓ Table '{settings.DYNAMODB_TABLE}' exists")
        print(f"  Status: {table.table_status}")
        print(f"  Item count: {table.item_count}")

        # Check GSI
        gsi_found = False
        for gsi in table.global_secondary_indexes or []:
            if gsi["IndexName"] == "GSI_UserDate":
                gsi_found = True
                print("✓ GSI 'GSI_UserDate' exists")
                print(f"  Status: {gsi['IndexStatus']}")
                break

        if not gsi_found:
            print("✗ GSI 'GSI_UserDate' NOT FOUND")
            print(
                "  Available GSIs:",
                [g["IndexName"] for g in (table.global_secondary_indexes or [])],
            )

    except Exception as e:
        print(f"✗ Error accessing table '{settings.DYNAMODB_TABLE}': {e}")
        print("\nConfiguration:")
        print(f"  Region: {settings.AWS_DEFAULT_REGION}")
        print(f"  Endpoint: {settings.DYNAMODB_ENDPOINT}")
        print(f"  Table: {settings.DYNAMODB_TABLE}")


if __name__ == "__main__":
    check_table()
