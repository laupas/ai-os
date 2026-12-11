from pydantic import BaseModel, Field


class TriggerPreviewRequest(BaseModel):
    """A schedule the console is still editing, to show when it would run."""

    cron: list[str] = Field(min_length=1, max_length=20)
    timezone: str = "Europe/Zurich"
