from pydantic import BaseModel

from aios.entities.usage.token_counts import TokenCounts


class TurnMetrics(BaseModel):
    """What one agent turn used, as Claude reported it."""

    tokens: TokenCounts = TokenCounts()
    cost_usd: float = 0.0
    """Claude's own estimate at API prices, also when signed in with a subscription."""
    duration_ms: int = 0
    num_turns: int = 0
    """Model round trips within the turn."""
    models: dict[str, float] = {}
    """Cost per model."""
    tools: dict[str, int] = {}
    """Calls per tool name, e.g. `mcp__outlook__send_mail`."""
    agents: dict[str, TokenCounts] = {}
    """Tokens per agent: the main one and those it handed work to."""
    services: dict[str, float] = {}
    """What paid services the turn used cost, estimated by ai-os, e.g. `images`."""

    @property
    def total_usd(self) -> float:
        """Claude's cost and the services', what budgets count."""
        return self.cost_usd + sum(self.services.values())
