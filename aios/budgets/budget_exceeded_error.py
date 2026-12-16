from aios.budgets.budget_status import BudgetStatus
from aios.engine.turn_refused_error import TurnRefusedError


class BudgetExceededError(TurnRefusedError):
    """A turn refused because a budget it counts against is used up."""

    def __init__(self, reply: str, status: BudgetStatus) -> None:
        super().__init__(reply)
        self.status = status
