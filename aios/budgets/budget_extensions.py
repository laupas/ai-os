from datetime import date

from aios.budgets.budget_calendar import BudgetCalendar
from aios.common.id_generator import IdGenerator
from aios.entities.budgets.budget_extension import BudgetExtension
from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope
from aios.storage.collection import Collection


class BudgetExtensions:
    """One-off extensions of a budget for the current period. The collection is
    audited, so who granted or revoked what, and why, is in the audit trail."""

    def __init__(
        self,
        extensions: Collection[BudgetExtension],
        calendar: BudgetCalendar,
        ids: IdGenerator,
    ) -> None:
        self._extensions = extensions
        self._calendar = calendar
        self._ids = ids

    def amount(
        self,
        scope: BudgetScope,
        target: str,
        period: BudgetPeriod,
        start: date,
        user_id: str | None = None,
    ) -> float:
        return sum(
            e.amount_usd
            for e in self._extensions.filter(
                lambda e: (
                    e.scope is scope
                    and e.target == target
                    and e.period is period
                    and e.period_start == start
                    and e.user_id == user_id
                )
            )
        )

    def current(self) -> list[BudgetExtension]:
        """The extensions of the periods running now."""
        today = self._calendar.today()
        return sorted(
            self._extensions.filter(lambda e: e.period_start == e.period.start_of(today)),
            key=lambda e: e.at,
        )

    async def grant(
        self,
        scope: BudgetScope,
        target: str,
        period: BudgetPeriod,
        amount_usd: float,
        reason: str,
        granted_by: str,
        user_id: str | None = None,
    ) -> BudgetExtension:
        extension = BudgetExtension(
            id=self._ids.new_id(),
            scope=scope,
            target=target,
            user_id=user_id,
            period=period,
            period_start=period.start_of(self._calendar.today()),
            amount_usd=amount_usd,
            reason=reason,
            granted_by=granted_by,
            at=self._calendar.now(),
        )
        return await self._extensions.put(extension)

    async def revoke(self, extension_id: str) -> BudgetExtension | None:
        extension = self._extensions.get(extension_id)
        if extension is not None:
            await self._extensions.delete(extension_id)
        return extension
