import asyncio

from aios.admission.admitted_turn import AdmittedTurn
from aios.admission.turn_admission import TurnAdmission
from aios.admission.turn_priority import TurnPriority
from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.common.clock import Clock
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.progress.progress_event import ProgressEvent

QUEUE_TOOL = "aios:queue"


class AdmittingAgentEngine(AgentEngine):
    """Runs a turn on another engine once `TurnAdmission` gives it a slot, and says
    so in the turn's progress while it waits. The wait is not part of the turn's
    time limit: that starts in the engine inside.

    A turn whose main agent runs on a runner takes no slot: its CLI runs there,
    and the runner counts its own runs."""

    def __init__(
        self,
        inner: AgentEngine,
        admission: TurnAdmission,
        agents: AgentCatalog,
        clock: Clock,
    ) -> None:
        self._inner = inner
        self._admission = admission
        self._agents = agents
        self._clock = clock

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        if self._on_runner(request):
            return await self._inner.run_turn(request, on_progress, on_text)

        async def waiting(ahead: int) -> None:
            label = (
                "Waiting for a free slot"
                if ahead == 0
                else f"Waiting for a free slot ({ahead} ahead)"
            )
            await on_progress(ProgressEvent(label=label, tool_name=QUEUE_TOOL))

        loop = asyncio.get_running_loop()
        asked = loop.time()
        async with self._admission.admit(self._turn(request), waiting) as slot:
            queued = round(loop.time() - asked, 1)
            admitted = request.model_copy(update={"slot": slot, "queued_seconds": queued})
            return await self._inner.run_turn(admitted, on_progress, on_text)

    def _on_runner(self, request: TurnRequest) -> bool:
        try:
            return self._agents.main(request.conversation.agent).remote
        except AgentUnavailableError:
            return False  # the engine inside says why

    def _turn(self, request: TurnRequest) -> AdmittedTurn:
        return AdmittedTurn(
            conversation_id=request.conversation.id,
            user_id=request.user.id,
            user_name=request.user.name,
            agent=request.conversation.agent or AgentCatalog.ORCHESTRATOR,
            priority=self._priority(request),
            since=self._clock.now(),
        )

    @staticmethod
    def _priority(request: TurnRequest) -> TurnPriority:
        if request.workflow is not None:
            return TurnPriority.WORKFLOW
        if request.trigger_id is not None:
            return TurnPriority.TRIGGER
        return TurnPriority.INTERACTIVE
