from typing import Literal

from pydantic import BaseModel, ConfigDict


class PasswordSettings(BaseModel):
    """The `password` login's second step, after the right name and password."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    second_factor: Literal["totp_or_chat", "totp", "none"] = "totp_or_chat"
    """`totp_or_chat`: a code from an authenticator app, or one ai-os sends to the
    user's chat (Slack, Teams, Signal, mail), as the user chooses; `totp`: only the
    app's; `none`: the password alone. Someone without an app set up gets the chat
    code, or, with no chat either (or with `totp`), sets the app up right there."""
