from croniter import croniter
from pydantic import BaseModel, ConfigDict, Field, field_validator


class MemoryConsolidationConfig(BaseModel):
    """Memory consolidation: on its cron times the `memory` agent reads each user's
    conversations since their last pass and proposes memories to add, merge and
    remove. ai-os applies them only as the user (and, for shared memories, an
    approver) allows; every change can be undone."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = False
    """Off, no pass runs by itself; Run now under Settings still works."""
    cron: list[str] = ["0 3 * * *"]
    """When to run: five-field cron expressions in the `timezone` above; the earliest
    next one runs. `0 3 * * *` is nightly at 03:00."""
    max_input_chars: int = Field(40000, ge=2000, le=400000)
    """The most text one user's pass reads: their memories and the new messages,
    oldest first. What does not fit is read on the next pass."""
    max_message_chars: int = Field(2000, ge=200, le=20000)
    """The most of one message a pass reads; the rest of a longer one is cut off."""
    first_pass_days: int = Field(7, ge=1, le=365)
    """How far back a user's first pass reads."""
    keep_days: int = Field(30, ge=1, le=3650)
    """Days a pass keeps the previous version of what it changed (so it can be
    undone), and its changes waiting for a decision; after that they expire."""

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, expressions: list[str]) -> list[str]:
        expressions = [e.strip() for e in expressions if e.strip()]
        if not expressions:
            raise ValueError("give at least one cron expression, e.g. 0 3 * * *")
        for expression in expressions:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        return expressions
