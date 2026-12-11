import asyncio
import logging

from aios.agents.agent_catalog import AgentCatalog
from aios.common.clock import Clock
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_failed_error import TurnFailedError
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_outcome import TurnOutcome
from aios.entities.usage.turn_usage import TurnUsage
from aios.usage.usage_log import UsageLog

log = logging.getLogger(__name__)


class MeteredAgentEngine(AgentEngine):
    """Runs a turn on another engine and records what it used, whatever the outcome.
    A failure to record never fails the turn."""

    def __init__(self, inner: AgentEngine, usage: UsageLog, clock: Clock) -> None:
        self._inner = inner
        self._usage = usage
        self._clock = clock

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        try:
            result = await self._inner.run_turn(request, on_progress, on_text)
        except TurnFailedError as exc:
            await self._record(request, TurnOutcome.ERROR, exc.metrics)
            raise
        except TimeoutError:
            await self._record(request, TurnOutcome.TIMEOUT, None)
            raise
        except asyncio.CancelledError:
            await asyncio.shield(self._record(request, TurnOutcome.STOPPED, None))
            raise
        except Exception:
            await self._record(request, TurnOutcome.ERROR, None)
            raise
        await self._record(request, TurnOutcome.OK, result.metrics)
        return result

    async def _record(
        self, request: TurnRequest, outcome: TurnOutcome, metrics: TurnMetrics | None
    ) -> None:
        try:
            await self._usage.record(
                TurnUsage(
                    at=self._clock.now(),
                    user_id=request.user.id,
                    conversation_id=request.conversation.id,
                    channel=request.binding.channel,
                    trigger_id=request.trigger_id,
                    workflow=request.workflow,
                    agent=request.conversation.agent or AgentCatalog.ORCHESTRATOR,
                    outcome=outcome,
                    metrics=metrics,
                    queued_seconds=request.queued_seconds,
                )
            )
        except Exception:
            log.exception("could not record the usage of a turn")
