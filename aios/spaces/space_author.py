from pydantic import BaseModel


class SpaceAuthor(BaseModel):
    """Who saves a file: a person in the console, or an agent working for one."""

    user_id: str | None = None
    agent: str | None = None
    conversation_id: str | None = None
    ai_generated: bool = False
