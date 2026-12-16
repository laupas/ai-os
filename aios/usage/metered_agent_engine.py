import asyncio
import logging
from collections.abc import Callable

from aios.agents.agent_catalog import AgentCatalog
from aios.common.clock import Clock
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_failed_error import TurnFailedError
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_outcome import TurnOutcome
from aios.entities.usage.turn_usage import TurnUsage
from aios.usage.service_charges import ServiceCharges
from aios.usage.usage_sink import UsageSink

log = logging.getLogger(__name__)


class MeteredAgentEngine(AgentEngine):
    """Runs a turn on another engine and records what it used, whatever the outcome.
    A failure to record never fails the turn.

    What paid services cost during the turn (`ServiceCharges`, a picture) is added
    to its metrics, in the record and in the result, so a trigger run or workflow
    step shows it too. `estimated` says whether ai-os signs in with a subscription,
    where Claude's cost is only its estimate at API prices."""

    def __init__(
        self,
        inner: AgentEngine,
        usage: UsageSink,
        clock: Clock,
        charges: ServiceCharges | None = None,
        estimated: Callable[[], bool] = lambda: False,
    ) -> None:
        self._inner = inner
        self._usage = usage
        self._clock = clock
        self._charges = charges or ServiceCharges()
        self._estimated = estimated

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
        metrics = await self._record(request, TurnOutcome.OK, result.metrics)
        return result.model_copy(update={"metrics": metrics}) if metrics else result

    async def _record(
        self, request: TurnRequest, outcome: TurnOutcome, metrics: TurnMetrics | None
    ) -> TurnMetrics | None:
        services = self._charges.take(request.conversation.id)
        if services:
            metrics = (metrics or TurnMetrics()).model_copy(update={"services": services})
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
                    group_ids=list(request.user.group_ids),
                    estimated=self._estimated(),
                )
            )
        except Exception:
            log.exception("could not record the usage of a turn")
        return metrics
