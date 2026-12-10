from pydantic import BaseModel


class HandoffConfirmRequest(BaseModel):
    code: str
    """The code the embedded chat shows, typed by the user: proof they see that frame."""
