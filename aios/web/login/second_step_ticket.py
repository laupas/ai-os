from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SecondStepTicket(BaseModel):
    """A sign-in half done: the first step (a password, a single sign-on) passed,
    the second step is due."""

    id: str
    user_id: str
    mode: str
    """The login whose first step passed; only it finishes the ticket."""
    factor: str
    """Its `second_factor` setting when the first step passed."""
    expires: datetime
    tries: int = 0
    shown: dict[str, Any] = {}
    """What the login page was told for this step (`methods`, `enroll`), to tell it
    again after a redirect."""
    enroll_secret: str | None = None
    """When the user sets up an authenticator app right here: its new secret."""
    enrolled: bool = False
    """The app was just set up: the recovery codes were shown, the step is passed."""
