import logging

from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_notifier import BudgetNotifier
from aios.budgets.turn_cost_estimate import TurnCostEstimate
from aios.entities.usage.turn_usage import TurnUsage
from aios.usage.usage_sink import UsageSink

log = logging.getLogger(__name__)


class LedgeredUsageSink(UsageSink):
    """Records a turn's usage in the log and then counts it for the budgets: the
    ledger's running totals, the estimate of what the next turn costs, and the
    notices. The log is the record; the rest is derived from the same entry, so
    there is no second counter that could disagree with the Usage page."""

    def __init__(
        self,
        log_sink: UsageSink,
        ledger: BudgetLedger,
        estimate: TurnCostEstimate,
        notifier: BudgetNotifier | None = None,
    ) -> None:
        self._log = log_sink
        self._ledger = ledger
        self._estimate = estimate
        self._notifier = notifier

    async def record(self, usage: TurnUsage) -> None:
        await self._log.record(usage)
        self._ledger.add(usage)
        self._estimate.observe(usage)
        if self._notifier is not None:
            try:
                await self._ledger.ready()
                await self._notifier.after(usage)
            except Exception:
                log.exception("could not check the budgets after a turn")
