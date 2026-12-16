from pydantic import BaseModel, ConfigDict, Field


class BudgetLimit(BaseModel):
    """How much may be spent, in US dollars as the Usage page shows them, per day
    and per month in ai-os's time zone. Either may be left out; 0 allows nothing."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    day: float | None = Field(default=None, ge=0)
    """The most per day, in USD."""
    month: float | None = Field(default=None, ge=0)
    """The most per calendar month, in USD."""
