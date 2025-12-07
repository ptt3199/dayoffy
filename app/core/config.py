from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SLACK_BOT_TOKEN: str
    SLACK_APP_TOKEN: Optional[str] = None
    SLACK_SIGNING_SECRET: str

    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_DEFAULT_REGION: str = "us-east-1"

    DYNAMODB_ENDPOINT: Optional[str] = "http://localhost:8000"  # For local usage
    DYNAMODB_TABLE: str = "dayoffy_requests"

    GAS_WEB_APP_URL: Optional[str] = None
    GAS_SECRET: Optional[str] = None

    GOOGLE_SHEETS_CREDENTIALS_JSON: Optional[str] = None
    GOOGLE_SHEETS_CREDENTIALS_FILE: Optional[str] = None
    GOOGLE_SHEET_ID: Optional[str] = None

    SLACK_REPORT_CHANNEL_ID: Optional[str] = None
    SLACK_MANAGER_ID: Optional[str] = None

    ENVIRONMENT: str = "production"

    class Config:
        env_file = ".env"


settings = Settings()
