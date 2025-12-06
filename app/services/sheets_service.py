import requests
from app.core.config import settings
from ..core import get_logger

logger = get_logger(__name__)


class SheetsService:
    @staticmethod
    def sync_request(request_data: dict):
        if not settings.GAS_WEB_APP_URL:
            logger.warning("GAS_WEB_APP_URL not set, skipping sync.")
            return

        payload = {
            "action": "upsert",
            "secret": settings.GAS_SECRET,
            "data": request_data,
        }

        try:
            resp = requests.post(settings.GAS_WEB_APP_URL, json=payload)
            resp.raise_for_status()
            logger.info(f"Synced request {request_data.get('id')} to Sheets.")
        except Exception as e:
            logger.error(f"Failed to sync to Sheets: {e}")
