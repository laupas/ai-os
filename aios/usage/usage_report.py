from datetime import date

from pydantic import BaseModel

from aios.usage.day_usage import DayUsage
from aios.usage.trigger_usage import TriggerUsage
from aios.usage.usage_totals import UsageTotals
from aios.usage.user_usage import UserUsage
from aios.usage.workflow_usage import WorkflowUsage


class UsageReport(BaseModel):
    """Usage from `start` to `end` (both days included, in ai-os's time zone)."""

    start: date
    end: date
    totals: UsageTotals = UsageTotals()
    users: list[UserUsage] = []
    days: list[DayUsage] = []
    triggers: list[TriggerUsage] = []
    workflows: list[WorkflowUsage] = []
    agents: dict[str, int] = {}
    connectors: dict[str, int] = {}
    models: dict[str, float] = {}
    channels: dict[str, int] = {}
    services: dict[str, float] = {}
    """What paid services cost, estimated by ai-os, e.g. `images`."""
    estimated: bool = False
    """Some of the costs are Claude's estimates at API prices (a subscription)."""
