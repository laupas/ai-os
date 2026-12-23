from typing import Any

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """What the login page sends: the fields of whichever way is in use."""

    mode: str | None = None
    """Which login, where more than one is offered."""
    user_id: str | None = None
    username: str | None = None
    password: str | None = None
    code: str | None = None
    ticket: str | None = None
    """password: the second step's ticket, from the first step's answer."""
    method: str | None = None
    """The second step: `totp`, `chat`, `recovery`, `enroll`, `done` or `status`."""
    credential: dict[str, Any] | None = None
    """passkey: the browser's answer to the challenge named by `ticket`."""
