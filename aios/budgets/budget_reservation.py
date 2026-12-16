from pydantic import BaseModel

from aios.entities.budgets.budget_scope import BudgetScope


class BudgetReservation(BaseModel):
    """What a running turn holds of the budgets it counts against, until its cost
    is known (`BudgetLedger.reserve`)."""

    id: int
    keys: list[tuple[BudgetScope, str]]
    usd: float
