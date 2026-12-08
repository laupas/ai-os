from pydantic import BaseModel


class ConversationTeamsRequest(BaseModel):
    """The teams a conversation is shared with, all of them."""

    team_ids: list[str]
