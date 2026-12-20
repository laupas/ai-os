from pydantic import BaseModel

from aios.approvals.allow_request import AllowRequest


class AnswerRequest(BaseModel):
    answer: str
    voice: bool = False
    """The answer was spoken, and only some questions may be answered that way."""
    allow: AllowRequest | None = None
    """With a Yes: allow calls like it from now on, as far as `scope` says."""
