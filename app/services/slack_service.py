from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from ..core import get_logger, settings

logger = get_logger(__name__)


class SlackService:
    def __init__(self):
        self.client = WebClient(token=settings.SLACK_BOT_TOKEN)

    def send_dm(self, user_id: str, text: str, blocks: list = None) -> tuple[str, str]:
        try:
            logger.info(f"Sending DM to {user_id}")
            response = self.client.chat_postMessage(
                channel=user_id, text=text, blocks=blocks
            )
            # Important: Get the actual channel ID (DM ID) from response, not just the input user_id
            channel_id = response["channel"]
            ts = response["ts"]
            logger.info(f"DM sent. TS: {ts}, Channel: {channel_id}")
            return ts, channel_id
        except SlackApiError as e:
            logger.error(f"Error sending DM: {e}")
            return None, None

    def update_message(self, channel_id: str, ts: str, text: str, blocks: list = None):
        try:
            self.client.chat_update(channel=channel_id, ts=ts, text=text, blocks=blocks)
        except SlackApiError as e:
            logger.error(f"Error updating message: {e}")

    def post_to_channel(
        self, channel_id: str, text: str, blocks: list = None
    ) -> tuple[str, str]:
        # Similar to send_dm but explicit naming
        return self.send_dm(channel_id, text, blocks)

    def delete_message(self, channel_id: str, ts: str):
        try:
            self.client.chat_delete(channel=channel_id, ts=ts)
        except SlackApiError as e:
            logger.error(f"Error deleting message: {e}")

    def post_ephemeral(self, channel_id: str, user_id: str, text: str):
        try:
            self.client.chat_postEphemeral(channel=channel_id, user=user_id, text=text)
        except SlackApiError as e:
            logger.error(f"Error posting ephemeral message: {e}")
