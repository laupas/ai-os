from typing import Literal

from pydantic import BaseModel, ConfigDict


class SsoSettings(BaseModel):
    """The single sign-on's optional second step, after the provider vouched for
    the address."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    second_factor: Literal["none", "totp_or_chat", "totp"] = "none"
    """`none` (the default): the provider's sign-in is enough, its own MFA applies;
    `totp_or_chat` or `totp`: a code as after a password (`PasswordSettings`)."""
