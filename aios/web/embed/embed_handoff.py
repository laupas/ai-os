from datetime import datetime

from pydantic import BaseModel


class EmbedHandoff(BaseModel):
    """A sign-in of an embedded chat under way: the frame started it and waits; a
    console window confirms it for its user; the frame then collects a session
    token once. Kept in memory only, for a few minutes."""

    id: str
    embed_id: str
    secret_sha256: str
    """Only the frame that started it knows the secret, so only it can collect."""
    code: str
    """Shown in the frame only, and typed in the window that confirms."""
    tries: int = 0
    """Wrong codes typed so far."""
    expires_at: datetime
    user_id: str | None = None
    token: str | None = None
    """The session token, from the confirmation until the frame collects it."""
