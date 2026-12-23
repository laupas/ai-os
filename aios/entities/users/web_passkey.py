from datetime import datetime

from pydantic import BaseModel


class WebPasskey(BaseModel):
    """A passkey a user added for the console's passkey login. Only its public half
    is kept, in the data dir, never in git: it proves nothing without the device.
    `id` is a hash of the credential id, which can be longer than a file name."""

    id: str
    credential_id: str
    """As the browser names it (base64url)."""
    user_id: str
    name: str
    public_key: str
    """The COSE public key (base64url)."""
    sign_count: int = 0
    transports: list[str] = []
    backed_up: bool = False
    """Synced to the user's other devices (an Apple, Google or password manager account)."""
    created_at: datetime
    last_used_at: datetime | None = None
