import os
import sys

import boto3

# Add app to path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from app.core.config import settings


def create_table():
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=settings.AWS_DEFAULT_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        endpoint_url=settings.DYNAMODB_ENDPOINT,
    )

    table_name = settings.DYNAMODB_TABLE

    try:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": "id", "KeyType": "HASH"},  # Partition key
            ],
            AttributeDefinitions=[
                {"AttributeName": "id", "AttributeType": "S"},
                {"AttributeName": "created_by", "AttributeType": "S"},
                {"AttributeName": "start_date", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "GSI_UserDate",
                    "KeySchema": [
                        {"AttributeName": "created_by", "KeyType": "HASH"},
                        {"AttributeName": "start_date", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                    "ProvisionedThroughput": {
                        "ReadCapacityUnits": 5,
                        "WriteCapacityUnits": 5,
                    },
                }
            ],
            ProvisionedThroughput={"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
        )
        print(f"Table {table_name} creating...")
        table.wait_until_exists()
        print(f"Table {table_name} created successfully!")
    except Exception as e:
        print(f"Error creating table: {e}")


if __name__ == "__main__":
    create_table()
