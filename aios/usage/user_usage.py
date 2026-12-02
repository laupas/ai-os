from datetime import datetime

from pydantic import BaseModel

from aios.usage.usage_totals import UsageTotals


class UserUsage(BaseModel):
    """One user's share of a report."""

    user_id: str
    name: str
    totals: UsageTotals = UsageTotals()
    triggered: UsageTotals = UsageTotals()
    """The part of `totals` that triggers started."""
    channels: dict[str, int] = {}
    """Turns per channel."""
    agents: dict[str, int] = {}
    """Tokens per agent."""
    connectors: dict[str, int] = {}
    """Tool calls per connector, or per built-in tool."""
    models: dict[str, float] = {}
    """Cost per model."""
    conversations_new: int = 0
    conversations_active: int = 0
    conversations_total: int = 0
    triggers: int = 0
    triggers_enabled: int = 0
    memories: int = 0
    last_active: datetime | None = None
