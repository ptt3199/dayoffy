import boto3
from botocore.exceptions import ClientError

from ..core import get_logger, settings

logger = get_logger(__name__)


class S3Service:
    def __init__(self):
        self.s3 = boto3.client(
            "s3",
            region_name=settings.AWS_DEFAULT_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        self.bucket = settings.S3_BUCKET_NAME

    def upload_file(self, file_contents: bytes, key: str) -> bool:
        """Upload a file to S3 bucket."""
        try:
            self.s3.put_object(Bucket=self.bucket, Key=key, Body=file_contents)
            return True
        except ClientError as e:
            logger.error(f"Error uploading file to S3: {e}")
            return False

    def get_file(self, key: str) -> bytes:
        """Retrieve a file from S3 bucket."""
        try:
            response = self.s3.get_object(Bucket=self.bucket, Key=key)
            return response["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                logger.info(f"File not found in S3: {key}")
                return None
            logger.error(f"Error getting file from S3: {e}")
            return None

    def list_files(self, prefix: str) -> list[str]:
        """List files in S3 bucket with prefix."""
        try:
            response = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
            if "Contents" not in response:
                return []
            return [obj["Key"] for obj in response["Contents"]]
        except ClientError as e:
            logger.error(f"Error listing files in S3: {e}")
            return []
