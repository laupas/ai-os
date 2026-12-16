from aios.agents.agent_catalog import AgentCatalog
from aios.budgets.budget_gate import BudgetGate
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.user import User
from aios.triggers.trigger_gate import TriggerGate


class BudgetTriggerGate(TriggerGate):
    """Skips a trigger's run while a budget it would count against is used up: its
    user's, their groups', its agent's or its own."""

    def __init__(self, gate: BudgetGate) -> None:
        self._gate = gate

    async def refusal(self, trigger: Trigger, user: User) -> str | None:
        agent = None if trigger.workflow else (trigger.agent or AgentCatalog.ORCHESTRATOR)
        status = await self._gate.refusal(user, agent, trigger.id)
        return f"over budget: {status.label()} is used up" if status else None
