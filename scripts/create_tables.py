import os
import sys

import boto3
from botocore.exceptions import ClientError

# Add project root to sys.path so we can import app.core
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from app.core import settings


def create_tables():
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=settings.AWS_DEFAULT_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        endpoint_url=settings.DYNAMODB_ENDPOINT,
    )

    tables = [
        {
            "TableName": settings.DYNAMODB_CHECKIN_TABLE,
            "KeySchema": [
                {"AttributeName": "pk", "KeyType": "HASH"},  # Partition key
                {"AttributeName": "sk", "KeyType": "RANGE"},  # Sort key
            ],
            "AttributeDefinitions": [
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": settings.DYNAMODB_CONFIG_TABLE,
            "KeySchema": [
                {"AttributeName": "pk", "KeyType": "HASH"},  # Partition key
            ],
            "AttributeDefinitions": [
                {"AttributeName": "pk", "AttributeType": "S"},
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
    ]

    for table_def in tables:
        table_name = table_def["TableName"]
        try:
            print(f"Creating table {table_name}...")
            table = dynamodb.create_table(**table_def)
            table.wait_until_exists()
            print(f"Table {table_name} created successfully.")
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceInUseException":
                print(f"Table {table_name} already exists.")
            else:
                print(f"Error creating table {table_name}: {e}")


if __name__ == "__main__":
    create_tables()
