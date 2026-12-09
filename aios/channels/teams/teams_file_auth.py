from aios.channels.teams.teams_bot import TeamsBot
from aios.conversations.attachment import Attachment


class TeamsFileAuth:
    """The bot's token for an image Teams keeps behind it, and for nothing else: a
    file's download link is signed already (`Attachment.bot_auth`)."""

    def __init__(self, bot: TeamsBot) -> None:
        self._bot = bot

    async def headers(self, attachment: Attachment) -> dict[str, str]:
        if not attachment.bot_auth:
            return {}
        token = await self._bot.app_token()
        return {"Authorization": f"Bearer {token}"} if token else {}
