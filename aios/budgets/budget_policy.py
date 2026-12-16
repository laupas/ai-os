from collections.abc import Callable

from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_extensions import BudgetExtensions
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_status import BudgetStatus
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.users.user import User


class BudgetPolicy:
    """The budgets that apply to a turn, as they stand: the user's, each of the
    user's groups' (a shared pool, or the user's own share of a per-member one),
    the agent's and the trigger's, each per day and per month as configured
    (`budgets` in aios.yaml, read on each use), with this period's extensions.

    A per-member group budget is held against everything the member spends, like
    their own budget: it is the same limit given to each member."""

    def __init__(
        self,
        config: Callable[[], BudgetsConfig],
        ledger: BudgetLedger,
        extensions: BudgetExtensions,
        calendar: BudgetCalendar,
    ) -> None:
        self._config = config
        self._ledger = ledger
        self._extensions = extensions
        self._calendar = calendar

    def statuses(
        self, user: User | None, agent: str | None = None, trigger_id: str | None = None
    ) -> list[BudgetStatus]:
        """Every budget that applies, most used first. Call `BudgetLedger.ready`
        before."""
        config = self._config()
        found: list[BudgetStatus] = []
        if user is not None:
            if user.id in config.users:
                found += self._of(BudgetScope.USER, user.id, config.users[user.id])
            for group_id in user.group_ids:
                limit = config.groups.get(group_id)
                if limit is None:
                    continue
                if limit.per_member:
                    found += self._of(BudgetScope.GROUP, group_id, limit, member=user.id)
                else:
                    found += self._of(BudgetScope.GROUP, group_id, limit)
        if agent is not None and agent in config.agents:
            found += self._of(BudgetScope.AGENT, agent, config.agents[agent])
        if trigger_id is not None and trigger_id in config.triggers:
            found += self._of(BudgetScope.TRIGGER, trigger_id, config.triggers[trigger_id])
        return sorted(found, key=lambda s: -s.committed_fraction)

    def all(self, users: list[User]) -> list[BudgetStatus]:
        """Every configured budget, for the console: a per-member group budget once
        for each member."""
        config = self._config()
        found: list[BudgetStatus] = []
        for user_id, limit in config.users.items():
            found += self._of(BudgetScope.USER, user_id, limit)
        for group_id, limit in config.groups.items():
            if not limit.per_member:
                found += self._of(BudgetScope.GROUP, group_id, limit)
                continue
            for user in users:
                if group_id in user.group_ids:
                    found += self._of(BudgetScope.GROUP, group_id, limit, member=user.id)
        for agent, limit in config.agents.items():
            found += self._of(BudgetScope.AGENT, agent, limit)
        for trigger_id, limit in config.triggers.items():
            found += self._of(BudgetScope.TRIGGER, trigger_id, limit)
        return found

    def _of(
        self,
        scope: BudgetScope,
        target: str,
        limit: BudgetLimit,
        member: str | None = None,
    ) -> list[BudgetStatus]:
        # A per-member share counts what the member spends, like their own budget.
        counted = (BudgetScope.USER, member) if member else (scope, target)
        today = self._calendar.today()
        statuses = []
        for period, usd in ((BudgetPeriod.DAY, limit.day), (BudgetPeriod.MONTH, limit.month)):
            if usd is None:
                continue
            start = period.start_of(today)
            statuses.append(
                BudgetStatus(
                    scope=scope,
                    target=target,
                    user_id=member,
                    period=period,
                    period_start=start,
                    limit_usd=usd,
                    extension_usd=self._extensions.amount(scope, target, period, start, member),
                    spent_usd=self._ledger.spent(*counted, period),
                    reserved_usd=self._ledger.reserved(*counted),
                )
            )
        return statuses
