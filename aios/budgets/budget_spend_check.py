from aios.budgets.budget_gate import BudgetGate
from aios.entities.users.user import User
from aios.tools.service_spend_check import ServiceSpendCheck


class BudgetSpendCheck(ServiceSpendCheck):
    """Refuses a paid service whose cost would take the user's or a group's budget
    past its limit."""

    def __init__(self, gate: BudgetGate) -> None:
        self._gate = gate

    async def refusal(self, user: User, usd: float) -> str | None:
        status = await self._gate.cannot_afford(user, usd)
        if status is None:
            return None
        left = max(status.allowance_usd - status.spent_usd - status.reserved_usd, 0.0)
        return (
            f"The budget {status.label()} does not cover this (about {usd:.2f} USD, "
            f"{left:.2f} USD left). Tell the user; an administrator can raise it."
        )
