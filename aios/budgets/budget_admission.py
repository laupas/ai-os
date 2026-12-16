from pydantic import BaseModel

from aios.budgets.budget_reservation import BudgetReservation
from aios.budgets.budget_status import BudgetStatus


class BudgetAdmission(BaseModel):
    """The answer to whether a turn may start: what it holds while it runs, or the
    budget that refused it."""

    reservation: BudgetReservation | None = None
    refused: BudgetStatus | None = None
