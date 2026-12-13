import asyncio
import logging
from collections.abc import Callable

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
from aios.runners.overflow_seat import OverflowSeat
from aios.runners.runner_selector import RunnerSelector

log = logging.getLogger(__name__)


class AdmittingAgentEngine(AgentEngine):
    """Runs a turn on another engine once `TurnAdmission` gives it a slot, and says
    so in the turn's progress while it waits. The wait is not part of the turn's
    time limit: that starts in the engine inside.

    A turn whose main agent runs on a runner takes no slot: its CLI runs there,
    and the runner counts its own runs.

    Any other turn may overflow to a runner that takes overflow (`Runner.overflow`)
    and is open to the user. It tries the place of the conversation's last turn
    first, `overflow_after()` seconds at most: that runner, or a slot here. Then
    it takes whichever comes first, a slot here or an overflow runner with room.
    The session follows it (`HostRun.keep_session`), so moving loses nothing."""

    def __init__(
        self,
        inner: AgentEngine,
        admission: TurnAdmission,
        agents: AgentCatalog,
        clock: Clock,
        selector: RunnerSelector | None = None,
        overflow_after: Callable[[], float] = lambda: 10.0,
    ) -> None:
        self._selector = selector
        self._overflow_after = overflow_after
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
            await on_progress(ProgressEvent.waiting(label))

        loop = asyncio.get_running_loop()
        asked = loop.time()
        wait = self._overflow_after()
        last = request.conversation.last_host
        if last is not None and self._selector is not None:
            seat = await self._runner_of_last_turn(last, request, wait, on_progress)
            if seat is not None:
                return await self._overflowed(
                    request, seat, loop.time() - asked, on_progress, on_text
                )
            wait = 0.0  # waited already: whichever is free now
        escape = self._escape(request)
        async with self._admission.admit(self._turn(request), waiting, escape, wait) as place:
            queued = round(loop.time() - asked, 1)
            if isinstance(place, OverflowSeat):
                return await self._overflowed(request, place, queued, on_progress, on_text)
            admitted = request.model_copy(update={"slot": place, "queued_seconds": queued})
            return await self._inner.run_turn(admitted, on_progress, on_text)

    async def _runner_of_last_turn(
        self, runner_id: str, request: TurnRequest, wait: float, on_progress: ProgressCallback
    ) -> OverflowSeat | None:
        """A place on the runner the last turn ran on, waiting up to `wait` seconds
        while it is busy; None at once when it takes no overflow for the user now."""
        selector = self._selector
        assert selector is not None
        loop = asyncio.get_running_loop()
        give_up = loop.time() + wait
        told = False
        while selector.takes_overflow(runner_id, request.user):
            seat = selector.take_overflow(request.user, only=runner_id)
            if seat is not None or loop.time() >= give_up:
                return seat
            if not told:
                told = True
                await on_progress(ProgressEvent.waiting(f"Waiting for the runner {runner_id}"))
            await asyncio.sleep(min(1.0, max(give_up - loop.time(), 0.05)))
        return None

    def _escape(self, request: TurnRequest) -> Callable[[], OverflowSeat | None] | None:
        selector = self._selector
        if selector is None:
            return None
        return lambda: selector.take_overflow(request.user)

    async def _overflowed(
        self,
        request: TurnRequest,
        seat: OverflowSeat,
        queued: float,
        on_progress: ProgressCallback,
        on_text: TextCallback | None,
    ) -> TurnResult:
        log.info(
            "turn in %s for %s overflowed to runner %s",
            request.conversation.id,
            request.user.name,
            seat.runner_id,
        )
        moved = request.model_copy(
            update={
                "overflow_to": seat.runner_id,
                "overflow_run": seat.run_id,
                "queued_seconds": round(queued, 1),
            }
        )
        try:
            return await self._inner.run_turn(moved, on_progress, on_text)
        finally:
            seat.release()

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
