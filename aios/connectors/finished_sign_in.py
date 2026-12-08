from pydantic import BaseModel


class FinishedSignIn(BaseModel):
    """A sign-in whose tokens are stored."""

    connector: str
    user_id: str
    """Who started and finished it."""
    conversation_id: str | None = None
    """The conversation that asked for it, if it was started from a link there."""
