from pydantic import BaseModel


class SpaceText(BaseModel):
    """What a file says as text, or why it cannot be read as text."""

    text: str = ""
    problem: str | None = None
