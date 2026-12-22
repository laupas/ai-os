from datetime import datetime

from pydantic import BaseModel


class WebTotp(BaseModel):
    """A user's authenticator app for the password login's second step. `id` is the
    user's id. In the data dir, never in git: `secret` encrypted with the secrets
    key, the recovery codes only as hashes."""

    id: str
    secret: str
    """The app's shared secret, encrypted (`SecretBox`)."""
    created_at: datetime
    recovery: list[str] = []
    """SHA-256 of each unused recovery code; one is struck off when used."""
    last_step: int = 0
    """The last 30-second step a code was taken for: no code counts twice."""
