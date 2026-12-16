import logging
from datetime import timedelta

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.consolidation.consolidation_applier import ConsolidationApplier
from aios.consolidation.consolidation_decider import ConsolidationDecider
from aios.consolidation.consolidation_input import ConsolidationInput
from aios.consolidation.consolidation_plan_error import ConsolidationPlanError
from aios.consolidation.consolidation_plan_parser import ConsolidationPlanParser
from aios.consolidation.consolidation_prompt import ConsolidationPrompt
from aios.consolidation.consolidation_summary import ConsolidationSummary
from aios.consolidation.consolidation_turn import ConsolidationTurn
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.memories.consolidation_outcome import ConsolidationOutcome
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.users.user import User
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class UserConsolidation:
    """One user's pass: read what is new since their last pass, ask the `memory`
    agent for a plan, route each change (`ConsolidationDecider`), apply what may be
    applied at once (`ConsolidationApplier`), record the pass, and tell the user what
    waits for them (`ConsolidationSummary`).

    A user with nothing new is recorded as skipped without a turn, so a quiet night
    costs nothing. A failed pass is recorded with why, and reads the same messages
    again next time."""

    def __init__(
        self,
        passes: Collection[ConsolidationPass],
        material: ConsolidationInput,
        prompt: ConsolidationPrompt,
        turn: ConsolidationTurn,
        parser: ConsolidationPlanParser,
        decider: ConsolidationDecider,
        applier: ConsolidationApplier,
        summary: ConsolidationSummary,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._passes = passes
        self._material = material
        self._prompt = prompt
        self._turn = turn
        self._parser = parser
        self._decider = decider
        self._applier = applier
        self._summary = summary
        self._clock = clock
        self._ids = ids

    def latest(self, user_id: str) -> ConsolidationPass | None:
        runs = self._passes.filter(lambda p: p.user_id == user_id)
        return max(runs, key=lambda p: p.started_at, default=None)

    async def run(self, user: User, config: MemoryConsolidationConfig) -> ConsolidationPass:
        now = self._clock.now()
        last = self.latest(user.id)
        previous = last.read_until if last else None
        since = previous or now - timedelta(days=config.first_pass_days)
        run = ConsolidationPass(
            id=self._ids.new_id(), user_id=user.id, started_at=now, read_until=previous
        )
        material = await self._material.collect(user, since, config)
        if material.read_until is None:
            return await self._end(run, ConsolidationOutcome.SKIPPED)
        run = run.model_copy(
            update={
                "conversations": material.conversations,
                "messages": material.messages,
                "input_chars": material.chars,
                "truncated": material.truncated,
            }
        )
        await self._passes.put(run)
        try:
            answer = await self._turn.ask(user, self._prompt.build(user, material))
        except TurnFailedError as exc:
            return await self._end(run, ConsolidationOutcome.FAILED, str(exc), exc.metrics)
        try:
            plan = self._parser.parse(answer.text)
        except ConsolidationPlanError as exc:
            return await self._end(run, ConsolidationOutcome.FAILED, str(exc), answer.metrics)
        changes = self._decider.decide(user, plan, material.memories)
        run = run.model_copy(update={"changes": changes, "read_until": material.read_until})
        await self._passes.put(run)
        for change in changes:
            if change.status is ConsolidationStatus.APPLIED:
                await self._applier.apply(run, change)
        run = self._passes.get(run.id) or run
        useful = [c for c in run.changes if c.status is not ConsolidationStatus.DROPPED]
        outcome = ConsolidationOutcome.CHANGED if useful else ConsolidationOutcome.NOTHING
        run = await self._end(run, outcome, metrics=answer.metrics)
        try:
            await self._summary.send(user, run)
        except Exception:
            log.exception("memory consolidation: could not tell %s", user.id)
        return run

    async def _end(
        self,
        run: ConsolidationPass,
        outcome: ConsolidationOutcome,
        error: str | None = None,
        metrics: TurnMetrics | None = None,
    ) -> ConsolidationPass:
        update: dict[str, object] = {
            "outcome": outcome,
            "finished_at": self._clock.now(),
            "error": error,
        }
        if metrics is not None:
            update |= {"tokens": metrics.tokens, "cost_usd": metrics.cost_usd}
        current = self._passes.get(run.id) or run
        return await self._passes.put(current.model_copy(update=update))
