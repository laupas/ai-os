from pydantic import BaseModel

from aios.usage.usage_totals import UsageTotals


class TriggerUsage(BaseModel):
    """What one trigger's runs used."""

    trigger_id: str
    name: str
    """The trigger's name (its id now; kept for the console's sake)."""
    user_id: str
    totals: UsageTotals = UsageTotals()
