from collections import deque
from collections.abc import Callable

from aios.config.budgets_config import BudgetsConfig
from aios.entities.usage.turn_usage import TurnUsage

KEPT = 50


class TurnCostEstimate:
    """What a turn about to start will probably cost: the average of the last turns
    that cost anything, never less than `budgets.reserve_usd`. What a running turn
    holds of a budget (`BudgetGate`)."""

    def __init__(self, config: Callable[[], BudgetsConfig]) -> None:
        self._config = config
        self._recent: deque[float] = deque(maxlen=KEPT)

    def observe(self, turn: TurnUsage) -> None:
        if turn.total_usd > 0:
            self._recent.append(turn.total_usd)

    def usd(self) -> float:
        average = sum(self._recent) / len(self._recent) if self._recent else 0.0
        return max(average, self._config().reserve_usd)
