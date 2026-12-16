from datetime import date

from pydantic import BaseModel, computed_field

from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope


class BudgetStatus(BaseModel):
    """One budget for one period as it stands now: its limit, what an extension
    adds, what has been spent and what running turns hold of it."""

    scope: BudgetScope
    target: str
    """The user, group, agent or trigger."""
    user_id: str | None = None
    """For a group's budget per member: the member whose share this is."""
    period: BudgetPeriod
    period_start: date
    limit_usd: float
    extension_usd: float = 0.0
    spent_usd: float = 0.0
    reserved_usd: float = 0.0

    @computed_field  # type: ignore[prop-decorator]
    @property
    def allowance_usd(self) -> float:
        return self.limit_usd + self.extension_usd

    @computed_field  # type: ignore[prop-decorator]
    @property
    def fraction(self) -> float:
        """How much of it is spent: 1.0 is all of it."""
        if self.allowance_usd <= 0:
            return 1.0
        return self.spent_usd / self.allowance_usd

    @property
    def committed_fraction(self) -> float:
        """Spent and held by running turns together."""
        if self.allowance_usd <= 0:
            return 1.0
        return (self.spent_usd + self.reserved_usd) / self.allowance_usd

    @property
    def key(self) -> str:
        """Names the budget and its period, for notices."""
        member = f"/{self.user_id}" if self.user_id else ""
        return f"{self.scope}:{self.target}{member}:{self.period}:{self.period_start}"

    def label(self) -> str:
        """What it is, for people: `user pascal, month`."""
        who = f"{self.scope} {self.target}"
        if self.user_id:
            who += f" (per member, {self.user_id})"
        return f"{who}, {self.period}"
