from pydantic import BaseModel

from aios.usage.usage_totals import UsageTotals


class TriggerUsage(BaseModel):
    """What one trigger's runs used."""

    trigger_id: str
    name: str
    """The trigger's name, or its id once it is deleted."""
    user_id: str
    totals: UsageTotals = UsageTotals()
