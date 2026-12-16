from pydantic import BaseModel

from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_outcome import TurnOutcome
from aios.entities.usage.turn_usage import TurnUsage


class UsageTotals(BaseModel):
    """Turns added up: tokens, cost, how many, how many failed, time spent."""

    tokens: TokenCounts = TokenCounts()
    cost_usd: float = 0.0
    """Claude's cost and the paid services' together."""
    turns: int = 0
    errors: int = 0
    duration_ms: int = 0

    def add(self, turn: TurnUsage) -> None:
        self.turns += 1
        if turn.outcome in (TurnOutcome.ERROR, TurnOutcome.TIMEOUT):
            self.errors += 1
        if turn.metrics is not None:
            self.tokens = self.tokens.plus(turn.metrics.tokens)
            self.cost_usd += turn.metrics.total_usd
            self.duration_ms += turn.metrics.duration_ms
