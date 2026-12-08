from pydantic import BaseModel, Field


class TeamRequest(BaseModel):
    """A team as the console saves it, with who is in it."""

    id: str | None = None
    """Only when making one; None: made from the name."""
    name: str = Field(min_length=1)
    description: str = ""
    member_ids: list[str] = []
