from pydantic import BaseModel, ConfigDict, Field

from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope


class BudgetExtensionRequest(BaseModel):
    """An extension as the console asks for it."""

    model_config = ConfigDict(extra="forbid")

    scope: BudgetScope
    target: str
    period: BudgetPeriod
    amount_usd: float = Field(gt=0, le=100_000)
    reason: str = Field(min_length=1, max_length=500)
    user_id: str | None = None
