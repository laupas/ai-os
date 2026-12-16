from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.triggers.trigger_run_start import TriggerRunStart
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.storage.collection import Collection


class TriggerRunLog:
    """Records each run of a trigger (`TriggerRun`): once when it starts, once when
    it ends."""

    def __init__(self, runs: Collection[TriggerRun], clock: Clock, ids: IdGenerator) -> None:
        self._runs = runs
        self._clock = clock
        self._ids = ids

    async def start(self, trigger: Trigger, started_by: TriggerRunStart) -> TriggerRun:
        run = TriggerRun(
            id=self._ids.new_id(),
            trigger_id=trigger.id,
            user_id=trigger.user_id,
            started_by=started_by,
            started_at=self._clock.now(),
        )
        await self._runs.put(run)
        return run

    async def finish(
        self,
        run: TriggerRun,
        outcome: TriggerRunOutcome,
        metrics: TurnMetrics | None = None,
        **fields: object,
    ) -> TriggerRun:
        """`fields` are `TriggerRun` fields (`conversation_id`, `error`, ...); the
        tokens and cost come from `metrics`, when the agent's turn reported them."""
        changes: dict[str, object] = {
            **fields,
            "outcome": outcome,
            "finished_at": self._clock.now(),
        }
        if metrics is not None:
            changes["tokens"] = metrics.tokens
            changes["cost_usd"] = metrics.total_usd
        finished = run.model_copy(update=changes)
        await self._runs.put(finished)
        return finished

    def of(self, trigger_id: str, limit: int | None = None) -> list[TriggerRun]:
        """A trigger's runs, the latest first."""
        runs = sorted(
            self._runs.filter(lambda r: r.trigger_id == trigger_id),
            key=lambda r: r.started_at,
            reverse=True,
        )
        return runs[:limit] if limit is not None else runs
