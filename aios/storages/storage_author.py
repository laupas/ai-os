from pydantic import BaseModel


class StorageAuthor(BaseModel):
    """Who saves a file: a person in the console, or an agent working for one."""

    user_id: str | None = None
    agent: str | None = None
    conversation_id: str | None = None
    ai_generated: bool = False
    synced_from: str | None = None
    """The connector a sync brought it through: no version is kept, the source
    keeps its own history."""
    source_url: str | None = None
    """Where the file's master is, for people and for citations."""
