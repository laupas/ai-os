from typing import Any


class LoginPending(Exception):
    """A sign-in needs another step (a code was sent, a second factor is due); the
    message says what to do, `data` what the login page needs for that step."""

    def __init__(self, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.data = data or {}
