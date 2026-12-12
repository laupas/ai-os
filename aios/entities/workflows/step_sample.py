from datetime import datetime
from typing import Any

from pydantic import BaseModel


class StepSample(BaseModel):
    """What a step answered once: in a test of it, or in a run."""

    output: Any = None
    at: datetime
    source: str = "test"
    """`test` (the step was tested in the editor) or `run` (taken from a run)."""
    user_id: str | None = None
    """Whose test it was: it ran with their rights, so only they see it."""
