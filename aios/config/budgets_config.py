from pydantic import BaseModel, ConfigDict, Field

from aios.config.budget_limit import BudgetLimit
from aios.config.group_budget_limit import GroupBudgetLimit


class BudgetsConfig(BaseModel):
    """Spending limits, in USD as the Usage page counts them (Claude's figure, at API
    prices also with a subscription, plus paid services such as pictures). A turn
    that would count against a budget that is used up is refused before Claude is
    asked; one already running finishes. Applies without a restart."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    warn_at: float = Field(default=0.8, gt=0, le=1)
    """The share of a budget at which the user and the owners are told, once per
    period."""
    reserve_usd: float = Field(default=0.05, ge=0)
    """The least a running turn holds of a budget until its cost is known; the
    average cost of recent turns when that is more."""
    users: dict[str, BudgetLimit] = {}
    """By user id."""
    groups: dict[str, GroupBudgetLimit] = {}
    """By group id."""
    agents: dict[str, BudgetLimit] = {}
    """By agent name: the turns it is the main agent of (`orchestrator` for chats
    without an agent of their own), including the work it hands on."""
    triggers: dict[str, BudgetLimit] = {}
    """By trigger id: its runs, and the workflow runs it starts."""
    image_prices: dict[str, dict[str, float]] = {}
    """What a square picture costs, by provider (`openai`, `azure`, `gemini`,
    `local`) and quality (`low`, `medium`, `high`), in place of ai-os's own
    estimates. Portrait and landscape cost half as much again at OpenAI and Azure."""
