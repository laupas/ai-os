from aios.budgets.budget_admission import BudgetAdmission
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_policy import BudgetPolicy
from aios.budgets.budget_status import BudgetStatus
from aios.budgets.turn_cost_estimate import TurnCostEstimate
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.users.user import User


class BudgetGate:
    """Decides whether a turn may start, before Claude is asked. Every budget that
    applies is checked and the strictest decides: a turn is refused when what has
    been spent, plus what running turns hold, has reached any of them.

    An admitted turn holds an estimate of its cost (`TurnCostEstimate`) of every
    budget it counts against until its usage is recorded, so turns started together
    near a limit are let in only as far as the limit goes. The check and the
    reservation run without an await between them: on one event loop, no other
    turn can pass in between. A turn already running always finishes, so a budget
    can be exceeded by what was running when it filled up."""

    def __init__(
        self, policy: BudgetPolicy, ledger: BudgetLedger, estimate: TurnCostEstimate
    ) -> None:
        self._policy = policy
        self._ledger = ledger
        self._estimate = estimate

    async def admit(self, user: User, agent: str, trigger_id: str | None = None) -> BudgetAdmission:
        await self._ledger.ready()
        refused = self._refusal(self._policy.statuses(user, agent, trigger_id))
        if refused is not None:
            return BudgetAdmission(refused=refused)
        keys = [(BudgetScope.USER, user.id), (BudgetScope.AGENT, agent)]
        keys += [(BudgetScope.GROUP, g) for g in user.group_ids]
        if trigger_id:
            keys.append((BudgetScope.TRIGGER, trigger_id))
        return BudgetAdmission(reservation=self._ledger.reserve(keys, self._estimate.usd()))

    def release(self, admission: BudgetAdmission) -> None:
        if admission.reservation is not None:
            self._ledger.release(admission.reservation)

    async def refusal(
        self, user: User, agent: str | None = None, trigger_id: str | None = None
    ) -> BudgetStatus | None:
        """The budget that would refuse such a turn now, without holding anything:
        for a trigger or a workflow deciding whether to start at all."""
        await self._ledger.ready()
        return self._refusal(self._policy.statuses(user, agent, trigger_id))

    async def cannot_afford(self, user: User, usd: float) -> BudgetStatus | None:
        """The user's or group's budget that `usd` more would go past, for a paid
        service inside a turn (a picture)."""
        await self._ledger.ready()
        for status in self._policy.statuses(user):
            if status.spent_usd + status.reserved_usd + usd > status.allowance_usd:
                return status
        return None

    @staticmethod
    def _refusal(statuses: list[BudgetStatus]) -> BudgetStatus | None:
        """The most used budget among those reached; `statuses` come most used
        first."""
        reached = [s for s in statuses if s.committed_fraction >= 1.0]
        return reached[0] if reached else None
