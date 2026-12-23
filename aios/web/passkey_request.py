from typing import Any

from pydantic import BaseModel


class PasskeyRequest(BaseModel):
    """A new passkey: the browser's answer to the options, and a name for people."""

    name: str = ""
    credential: dict[str, Any]
