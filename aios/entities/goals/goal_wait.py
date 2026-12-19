from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class GoalWait(BaseModel):
    """What a waiting goal waits for, and when it is expected."""

    on: str = Field(min_length=1, max_length=500)
    """Who or what: "the plumber's offer", "Helvetia paying the claim"."""
    expected_at: datetime
    """When it should have happened; the goal is checked once this has passed."""

    @field_validator("expected_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("`expected_at` needs a timezone offset")
        return value
