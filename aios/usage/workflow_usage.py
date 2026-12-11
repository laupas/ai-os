from pydantic import BaseModel

from aios.usage.usage_totals import UsageTotals


class WorkflowUsage(BaseModel):
    """What one workflow's agent steps used for one user."""

    workflow: str
    user_id: str
    totals: UsageTotals = UsageTotals()
