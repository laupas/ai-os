from enum import StrEnum


class BudgetScope(StrEnum):
    """What a budget limits the spending of."""

    USER = "user"
    GROUP = "group"
    AGENT = "agent"
    TRIGGER = "trigger"
