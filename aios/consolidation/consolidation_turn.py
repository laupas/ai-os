import logging

from aios.consolidation.consolidation_mark import AGENT, MARK
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.turn_answer import TurnAnswer
from aios.conversations.turn_asker import TurnAsker
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.workflows.run_places import RunPlaces

log = logging.getLogger(__name__)

TITLE = "Memory consolidation"


class ConsolidationTurn:
    """Runs the `memory` agent once for a pass, as its user, in a conversation of
    the web console that stays hidden and is deleted afterwards: nobody is shown it,
    and only the plan in the reply is used. The conversation is marked
    (`trigger_id` = `memory-consolidation`), which is what `ConsolidationRunRule`
    refuses every tool by and what the Usage page records the turn under."""

    def __init__(
        self,
        conversations: Collection[Conversation],
        places: RunPlaces,
        resolver: ConversationResolver,
        asker: TurnAsker,
        deleter: ConversationDeleter,
    ) -> None:
        self._conversations = conversations
        self._places = places
        self._resolver = resolver
        self._asker = asker
        self._deleter = deleter

    async def ask(self, user: User, prompt: str) -> TurnAnswer:
        """The agent's answer; raises `TurnFailedError` when the turn fails, or when
        the web console is off and there is nowhere to run it hidden."""
        binding = await self._places.quiet(user, TITLE)
        if binding is None:
            raise TurnFailedError("memory consolidation needs the web console, which is off")
        conversation = await self._resolver.resolve(binding, user, AGENT)
        await self._resolver.update(conversation.id, hidden=True, trigger_id=MARK, title=TITLE)
        try:
            return await self._asker.ask(user, binding, prompt, AGENT, title=TITLE, trigger_id=MARK)
        finally:
            await self._deleter.delete(conversation.id)

    async def sweep(self) -> None:
        """Deletes the hidden conversations of passes ai-os did not finish (a restart)."""
        for conversation in self._conversations.filter(lambda c: c.trigger_id == MARK):
            log.info("memory consolidation: deleting a pass's conversation left from before")
            await self._deleter.delete(conversation.id)
