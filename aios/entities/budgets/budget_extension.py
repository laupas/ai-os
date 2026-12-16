from datetime import date, datetime

from pydantic import BaseModel, Field

from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope


class BudgetExtension(BaseModel):
    """More of one budget for one period only, granted by an administrator in the
    console. Audited (`budget-extensions`); it lapses with its period and is kept
    as the record of the grant."""

    id: str
    scope: BudgetScope
    target: str
    """The user, group, agent or trigger the budget is for."""
    user_id: str | None = None
    """For a group's budget per member: the member it is for; None for all."""
    period: BudgetPeriod
    period_start: date
    """The period it applies to: that day, or the first of that month."""
    amount_usd: float = Field(gt=0)
    reason: str
    granted_by: str
    """The id of the administrator who granted it."""
    at: datetime
