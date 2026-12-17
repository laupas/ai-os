from pydantic import BaseModel


class RerankOutcome(BaseModel):
    order: list[int]
    """Every passage's index, best first."""
    usd: float = 0.0
    """What the call cost, at API prices when signed in with a subscription."""
