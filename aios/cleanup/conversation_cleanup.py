from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.conversation import Conversation
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection


class ConversationCleanup(CleanupPart):
    """Deletes conversations without a new message since `before`, as Delete in the
    console does (`ConversationDeleter`). One that still waits for an answer, or has an
    unfinished workflow run, is kept: deleting it would leave them nowhere to go."""

    key = "conversations"

    def __init__(
        self,
        conversations: Collection[Conversation],
        deleter: ConversationDeleter,
        approvals: Collection[Approval],
        runs: Collection[WorkflowRun],
    ) -> None:
        self._conversations = conversations
        self._deleter = deleter
        self._approvals = approvals
        self._runs = runs

    async def clean(self, before: datetime) -> int:
        busy = {
            a.conversation_id for a in self._approvals.all() if a.status == ApprovalStatus.PENDING
        } | {r.conversation_id for r in self._runs.all() if not r.status.finished}
        old = self._conversations.filter(lambda c: c.updated_at < before and c.id not in busy)
        for conversation in old:
            await self._deleter.delete(conversation.id)
        return len(old)
