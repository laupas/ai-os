from aios.budgets.budget_gate import BudgetGate
from aios.entities.users.user import User
from aios.workflows.workflow_gate import WorkflowGate


class BudgetWorkflowGate(WorkflowGate):
    """Skips a workflow run while its user's or their groups' budget, or the
    budget of the trigger that starts it, is used up. Its agent steps are each
    held to their agent's budget too, when they run."""

    def __init__(self, gate: BudgetGate) -> None:
        self._gate = gate

    async def refusal(self, user: User, trigger_id: str | None) -> str | None:
        status = await self._gate.refusal(user, None, trigger_id)
        return f"over budget: {status.label()} is used up" if status else None
