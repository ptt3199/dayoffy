import os
import sys

import boto3

# Add app to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import settings


def create_tables():
    print(f"Connecting to DynamoDB at {settings.DYNAMODB_ENDPOINT or 'AWS Cloud'}...")

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=settings.AWS_DEFAULT_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        endpoint_url=settings.DYNAMODB_ENDPOINT,
    )

    # 1. Create Main Request Table if not exists
    try:
        table_name = settings.DYNAMODB_TABLE
        print(f"Checking table {table_name}...")
        try:
            table = dynamodb.Table(table_name)
            table.load()
            print(f"Table {table_name} already exists.")
        except Exception as e:
            if "ResourceNotFoundException" in str(e):
                print(f"Creating table {table_name}...")
                table = dynamodb.create_table(
                    TableName=table_name,
                    KeySchema=[
                        {"AttributeName": "id", "KeyType": "HASH"},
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
                    ProvisionedThroughput={
                        "ReadCapacityUnits": 5,
                        "WriteCapacityUnits": 5,
                    },
                )
                print("Table created successfully.")
            else:
                raise e
    except Exception as e:
        print(f"Error checking/creating request table: {e}")

    # 2. Create User Table
    try:
        user_table_name = settings.DYNAMODB_USER_TABLE
        print(f"Checking table {user_table_name}...")
        try:
            table = dynamodb.Table(user_table_name)
            table.load()
            print(f"Table {user_table_name} already exists.")
        except Exception as e:
            if "ResourceNotFoundException" in str(e):
                print(f"Creating table {user_table_name}...")
                table = dynamodb.create_table(
                    TableName=user_table_name,
                    KeySchema=[
                        {"AttributeName": "slack_id", "KeyType": "HASH"},
                    ],
                    AttributeDefinitions=[
                        {"AttributeName": "slack_id", "AttributeType": "S"},
                    ],
                    ProvisionedThroughput={
                        "ReadCapacityUnits": 5,
                        "WriteCapacityUnits": 5,
                    },
                )
                print("User Table created successfully.")
            else:
                raise e
    except Exception as e:
        print(f"Error checking/creating user table: {e}")


if __name__ == "__main__":
    create_tables()
