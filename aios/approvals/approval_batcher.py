import logging

from aios.approvals.approval_presenter_resolver import ApprovalPresenterResolver
from aios.approvals.batch_presenter import BatchPresenter
from aios.approvals.batchable import Batchable
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class ApprovalBatcher:
    """When a second approval is shown at a place where another one still waits, it
    shows them together: "N approvals waiting: approve all / review each", on the
    channels that can (`BatchPresenter`). A batch lists exactly the approvals
    pending there when it was shown; a later one makes a new batch. Which approvals
    wait where is kept in memory: a turn's approvals end with a restart anyway."""

    def __init__(
        self,
        approvals: Collection[Approval],
        batches: Collection[ApprovalBatch],
        presenters: ApprovalPresenterResolver,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._approvals = approvals
        self._batches = batches
        self._presenters = presenters
        self._clock = clock
        self._ids = ids
        self._waiting: dict[str, list[str]] = {}

    async def shown(self, approval: Approval, bindings: list[ChannelBinding]) -> None:
        self._forget_answered()
        if not Batchable.of(approval):
            return
        for binding in bindings:
            try:
                presenter = self._presenters.presenter_for(binding.channel)
            except KeyError:
                continue
            if not isinstance(presenter, BatchPresenter):
                continue
            key = binding.place_key()
            pending = self._still_pending(self._waiting.get(key, []))
            pending.append(approval)
            self._waiting[key] = [a.id for a in pending]
            if len(pending) < 2:
                continue
            batch = await self._batches.put(
                ApprovalBatch(
                    id=self._ids.new_id(),
                    binding=binding,
                    approval_ids=[a.id for a in pending],
                    created_at=self._clock.now(),
                )
            )
            try:
                await presenter.present_batch(batch, pending)
            except Exception:
                log.exception("could not show approve all %s on %s", batch.id, binding.channel)

    def _forget_answered(self) -> None:
        """Places where nothing waits any more are dropped, so the index stays small."""
        for key in [k for k, ids in self._waiting.items() if not self._still_pending(ids)]:
            del self._waiting[key]

    def _still_pending(self, ids: list[str]) -> list[Approval]:
        found = (self._approvals.get(i) for i in ids)
        return [a for a in found if a is not None and a.status is ApprovalStatus.PENDING]
