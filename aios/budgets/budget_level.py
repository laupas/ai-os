from enum import StrEnum


class BudgetLevel(StrEnum):
    """How far a budget is used, for the notices: past `warn_at`, or all of it."""

    WARNING = "warning"
    EXHAUSTED = "exhausted"
