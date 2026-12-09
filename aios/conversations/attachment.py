from pydantic import BaseModel


class Attachment(BaseModel):
    name: str
    mime_type: str
    url: str | None = None
    bot_auth: bool = False
    """The download needs the bot's own token (Teams' inline images)."""
