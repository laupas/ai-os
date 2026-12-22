from pydantic import BaseModel


class TotpRequest(BaseModel):
    """A code from the authenticator app (or a recovery code, where one counts)."""

    code: str = ""
