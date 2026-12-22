from datetime import datetime

from pydantic import BaseModel


class PasswordTicket(BaseModel):
    """A password sign-in half done: the password was right, the second step is due."""

    id: str
    user_id: str
    expires: datetime
    tries: int = 0
    enroll_secret: str | None = None
    """When the user sets up an authenticator app right here: its new secret."""
    enrolled: bool = False
    """The app was just set up: the recovery codes were shown, the step is passed."""
