import logging

from aios.agents.agent_catalog import AgentCatalog
from aios.budgets.budget_exceeded_error import BudgetExceededError
from aios.budgets.budget_gate import BudgetGate
from aios.budgets.budget_messages import BudgetMessages
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.users.user_language import UserLanguage

log = logging.getLogger(__name__)


class BudgetingAgentEngine(AgentEngine):
    """Asks the budgets (`BudgetGate`) before a turn starts and refuses it with a
    message for the person when one is used up, so Claude is never asked. It wraps
    admission, so a refused turn takes no slot and waits in no queue, and the
    metering, so a refusal is no turn in the statistics.

    An admitted turn's reservation is given back when it ends, however it ends;
    by then the metering below has recorded what it really cost."""

    def __init__(
        self,
        inner: AgentEngine,
        gate: BudgetGate,
        messages: BudgetMessages,
        languages: UserLanguage,
    ) -> None:
        self._inner = inner
        self._gate = gate
        self._messages = messages
        self._languages = languages

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        agent = request.conversation.agent or AgentCatalog.ORCHESTRATOR
        admission = await self._gate.admit(request.user, agent, request.trigger_id)
        if admission.refused is not None:
            log.info(
                "turn of %s refused: the budget %s is used up",
                request.user.id,
                admission.refused.label(),
            )
            language = self._languages.of(request.user)
            raise BudgetExceededError(
                self._messages.refused(admission.refused, language), admission.refused
            )
        try:
            return await self._inner.run_turn(request, on_progress, on_text)
        finally:
            self._gate.release(admission)
