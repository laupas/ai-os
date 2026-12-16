import logging

from aios.channels.owner_notice import OwnerNotice
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.thread_opener import ThreadOpener
from aios.conversations.turn_asker import TurnAsker
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.conversations.conversation import Conversation
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run_outcome import TriggerRunOutcome
from aios.entities.users.reach import WEB
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.triggers.quiet_verdicts import QuietVerdicts
from aios.triggers.trigger_run_end import TriggerRunEnd
from aios.users.default_groups import DefaultGroups
from aios.workflows.run_places import RunPlaces

log = logging.getLogger(__name__)

INSTRUCTIONS = (
    "This run checks things by itself and reaches the user only when something needs "
    "their attention. Work through the checklist above. If nothing needs the user's "
    "attention, call the tool `mcp__aios__nothing_to_report` with a one-line summary of "
    "what you checked, then end your turn: nothing is sent. Otherwise do not call it: "
    "your reply is sent to the user as a message, so write it for them, with only what "
    "needs their attention."
)


class QuietTriggerRun:
    """One run of a trigger that only reports when something needs attention
    (`Trigger.quiet`).

    The turn runs in a conversation of the web console that is hidden
    (`Conversation.hidden`) while the agent works, so nothing reaches the user yet.
    Then only the agent's call to `nothing_to_report` decides, never the reply's text:

    - called: the conversation is deleted; only the run's record stays (quiet);
    - not called: the conversation is shown and opened where the user gets runs, as
      for any trigger, and the reply sent there (reported);
    - the turn failed or timed out: the same, with the failure, and the owners are
      told too, unless the trigger's user is one (failed). A failure is never quiet,
      even after a `nothing_to_report`.

    A hidden conversation left by a run that ai-os did not finish (a restart) is
    deleted when the trigger runs next.
    """

    def __init__(
        self,
        conversations: Collection[Conversation],
        places: RunPlaces,
        threads: ThreadOpener,
        resolver: ConversationResolver,
        asker: TurnAsker,
        deleter: ConversationDeleter,
        delivery: ConversationDelivery,
        verdicts: QuietVerdicts,
        owners: OwnerNotice | None = None,
    ) -> None:
        self._conversations = conversations
        self._places = places
        self._threads = threads
        self._resolver = resolver
        self._asker = asker
        self._deleter = deleter
        self._delivery = delivery
        self._verdicts = verdicts
        self._owners = owners

    async def run(
        self, trigger: Trigger, user: User, prompt: str, title: str, teams: list[str]
    ) -> TriggerRunEnd | None:
        """How the run ended; None when there is no console to run it hidden in, so
        it has to run as an ordinary one."""
        await self._sweep(trigger.id)
        binding = await self._places.quiet(user, title)
        if binding is None:
            log.warning("trigger %s: no web console to stay quiet in; it reports", trigger.id)
            return None
        conversation = await self._resolver.resolve(binding, user, trigger.agent)
        await self._resolver.update(
            conversation.id, hidden=True, trigger_id=trigger.id, title=title
        )
        self._verdicts.expect(conversation.id)
        try:
            answer = await self._asker.ask(
                user,
                binding,
                f"{prompt}\n\n{INSTRUCTIONS}",
                trigger.agent,
                title=title,
                trigger_id=trigger.id,
            )
        except TurnFailedError as exc:
            self._verdicts.take(conversation.id)
            await self._show(
                conversation.id, user, trigger, title, teams, f"Something went wrong: {exc}"
            )
            await self._tell_owners(trigger, user, str(exc))
            return TriggerRunEnd.failed(str(exc), conversation_id=conversation.id)
        summary = self._verdicts.take(conversation.id)
        if summary is not None:
            await self._deleter.delete(conversation.id)
            return TriggerRunEnd(
                outcome=TriggerRunOutcome.QUIET, summary=summary, metrics=answer.metrics
            )
        await self._show(conversation.id, user, trigger, title, teams, answer.text)
        return TriggerRunEnd(
            outcome=TriggerRunOutcome.REPORTED,
            conversation_id=conversation.id,
            metrics=answer.metrics,
        )

    async def _show(
        self,
        conversation_id: str,
        user: User,
        trigger: Trigger,
        title: str,
        teams: list[str],
        text: str,
    ) -> None:
        """The conversation in the console and wherever the user gets runs, with
        `text` (already recorded in it) sent to the places that did not have it."""
        changes: dict[str, object] = {"hidden": False}
        if teams:
            changes["team_ids"] = teams
        conversation = await self._resolver.update(conversation_id, **changes)
        if conversation is None:
            return
        opened = await self._threads.open(user, title, trigger.channels, skip=[WEB])
        for binding in opened:
            conversation = await self._resolver.attach(conversation, binding)
        if opened:
            await self._delivery.send(conversation.model_copy(update={"bindings": opened}), text)

    async def _tell_owners(self, trigger: Trigger, user: User, error: str) -> None:
        if self._owners is None or DefaultGroups.OWNER in user.group_ids:
            return  # an owner hears it in the run's own conversation
        await self._owners.send(f"The trigger {trigger.id} of {user.name} failed: {error}")

    async def _sweep(self, trigger_id: str) -> None:
        left = self._conversations.filter(lambda c: c.hidden and c.trigger_id == trigger_id)
        for conversation in left:
            log.info("trigger %s: deleting a hidden run left from before", trigger_id)
            await self._deleter.delete(conversation.id)
