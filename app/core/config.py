import json
from typing import Any, Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .log import get_logger

logger = get_logger(__name__)


class Settings(BaseSettings):
    SLACK_BOT_TOKEN: str
    SLACK_APP_TOKEN: Optional[str] = None
    SLACK_SIGNING_SECRET: str
    SLACK_COMMAND: str = "/dayoff"

    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_DEFAULT_REGION: str = "ap-southeast-1"

    DYNAMODB_ENDPOINT: Optional[str] = (
        None  # None = use AWS, set to http://localhost:8000 for local
    )
    DYNAMODB_TABLE: str = "dayoffy_requests"
    DYNAMODB_USER_TABLE: str = "dayoffy_users"
    DYNAMODB_CHECKIN_TABLE: str = "dayoffy_checkins"
    DYNAMODB_CONFIG_TABLE: str = "dayoffy_monthly_config"
    DATABASE_CONNECTION_TIMEOUT: int = 10  # seconds
    SKIP_DB_CONNECTION_CHECK: bool = (
        False  # Skip database check on startup (useful for testing)
    )

    S3_BUCKET_NAME: str = "dayoffy-checkin-reports"

    GOOGLE_SHEETS_CREDENTIALS_JSON: Optional[str] = None
    GOOGLE_SHEET_ID: Optional[str] = None

    MIGRATION_API_KEY: Optional[str] = None

    SLACK_REPORT_CHANNEL_ID: Optional[str] = None
    SLACK_MANAGER_ID: Optional[str] = None

    # Admin Auth
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD_HASH: Optional[str] = None  # SHA256 Hash
    SECRET_KEY: str = "supersecretkeychangeinproduction"  # JWT Secret
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    ENVIRONMENT: str = "production"

    # Injected by App Runner (full JSON string of secret)
    APP_CONFIG: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def parse_app_config(cls, data: Any) -> Any:
        if isinstance(data, dict):
            app_config_str = data.get("APP_CONFIG")
            if app_config_str:
                logger.info("Found APP_CONFIG in settings. Use it to override env vars")
                try:
                    secret_values = json.loads(app_config_str)
                    # Merge secret values into data if not already present (env vars take precedence? or secrets?)
                    # Usually explicit env vars > secrets. But here secrets ARE the env vars.
                    # Let's override/fill missing
                    for key, value in secret_values.items():
                        logger.info(f"Setting {key}={value[:20]}...")
                        data[key] = value
                except json.JSONDecodeError:
                    pass  # Log warning?
                logger.info("App config parsed successfully")
        return data

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
