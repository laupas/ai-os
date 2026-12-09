from urllib.parse import urlparse

from aios.conversations.attachment import Attachment


class SlackFileAuth:
    """The bot token for downloading a file Slack sent, and only to Slack itself."""

    def __init__(self, bot_token: str) -> None:
        self._bot_token = bot_token

    async def headers(self, attachment: Attachment) -> dict[str, str]:
        host = urlparse(attachment.url or "").hostname or ""
        if urlparse(attachment.url or "").scheme == "https" and (
            host == "slack.com" or host.endswith(".slack.com")
        ):
            return {"Authorization": f"Bearer {self._bot_token}"}
        return {}
