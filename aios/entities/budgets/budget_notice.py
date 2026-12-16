from datetime import datetime

from pydantic import BaseModel


class BudgetNotice(BaseModel):
    """That a budget's warning or end was told, so it is told once per period, also
    across a restart."""

    id: str
    """A hash of `key`, safe as a file name whatever the budget's target is called."""
    key: str
    """The budget, its period and the level: `user:pascal:day:2026-12-15:warning`."""
    at: datetime
