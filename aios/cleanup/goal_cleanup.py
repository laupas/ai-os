from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.entities.conversations.conversation import Conversation
from aios.entities.goals.goal import Goal
from aios.storage.collection import Collection


class GoalCleanup(CleanupPart):
    """Deletes goals that ended (done or dropped) before `before`, and takes them
    off their conversations, which stay. Open, working and waiting goals are kept
    however old. The records of their follow-ups are the trigger runs' cleanup's."""

    key = "goals"

    def __init__(self, goals: Collection[Goal], conversations: Collection[Conversation]) -> None:
        self._goals = goals
        self._conversations = conversations

    async def clean(self, before: datetime) -> int:
        old = self._goals.filter(lambda g: g.state.ended and (g.ended_at or g.updated_at) < before)
        gone = {g.id for g in old}
        for conversation in self._conversations.filter(lambda c: c.goal_id in gone):
            await self._conversations.put(conversation.model_copy(update={"goal_id": None}))
        for goal in old:
            await self._goals.delete(goal.id)
        return len(old)
