import asyncio
from datetime import datetime, timedelta
from typing import Any

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.conversations.conversation_resolver import ConversationResolver
from aios.entities.goals.goal import Goal
from aios.entities.goals.goal_log_entry import GoalLogEntry
from aios.entities.goals.goal_log_kind import GoalLogKind
from aios.entities.goals.goal_state import GoalState
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_change import GoalChange
from aios.goals.goal_draft import GoalDraft
from aios.goals.goal_links import GoalLinks
from aios.goals.goal_owner_decision import GoalOwnerDecision
from aios.storage.collection import Collection


class GoalBook:
    """The only writer of goals: the console, the goal tools, the follow-ups and the
    overdue notice all change a goal here, so every change gets its log line and the
    follow-up time stays right.

    - Waiting (`state` waiting with `waiting_on`): the next check is when it was
      expected; a check moves it on by `recheck_days` while it keeps waiting.
    - Any other state clears it; ending a goal (done, dropped) stamps `ended_at`, so
      its follow-ups stop, and reopening it clears the stamp.
    - Moving the due date lets the overdue notice be sent again.

    Rights are not checked here: callers ask `GoalAccess` first. Who changed what is
    also in the audit trail (the collection is audited, with values).
    """

    def __init__(
        self,
        goals: Collection[Goal],
        clock: Clock,
        ids: IdGenerator,
        links: GoalLinks,
        resolver: ConversationResolver | None = None,
    ) -> None:
        self._goals = goals
        self._clock = clock
        self._ids = ids
        self._links = links
        self._resolver = resolver
        self._lock = asyncio.Lock()

    async def create(
        self, draft: GoalDraft, owner: GoalOwnerDecision, creator: str, actor: GoalActor
    ) -> Goal:
        now = self._clock.now()
        # Waiting on something without a state given: it waits, so it is followed up.
        waits = draft.waiting_on is not None and "state" not in draft.model_fields_set
        goal = Goal(
            id=self._ids.new_id(),
            title=draft.title.strip(),
            done_when=draft.done_when.strip(),
            owner_user_id=owner.owner_user_id,
            owner_team_id=owner.owner_team_id,
            created_by=creator,
            due_on=draft.due_on,
            state=GoalState.WAITING if waits else draft.state,
            next_steps=self._steps(draft.next_steps),
            waiting_on=draft.waiting_on,
            agent=draft.agent or None,
            created_at=now,
            updated_at=now,
        )
        goal = self._timed(goal, None, now)
        where = f" in conversation {actor.conversation_id}" if actor.conversation_id else ""
        goal = self._logged(goal, actor, GoalLogKind.CREATED, f"Created{where}.", now)
        async with self._lock:
            goal = await self._goals.put(goal)
        if actor.conversation_id is not None:
            await self._set_goal(actor.conversation_id, goal.id)
        return goal

    async def change(self, goal_id: str, change: GoalChange, actor: GoalActor) -> Goal | None:
        async with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None:
                return None
            now = self._clock.now()
            updated, lines = self._applied(goal, change)
            updated = self._timed(updated, goal, now)
            for kind, text in lines:
                updated = self._logged(updated, actor, kind, text, now)
            if updated == goal:
                return goal
            goal = await self._goals.put(updated.model_copy(update={"updated_at": now}))
        if actor.conversation_id is not None:
            await self._attach_quietly(actor, goal)
        return goal

    async def attach(self, conversation_id: str, goal_id: str | None, actor: GoalActor) -> None:
        """Makes the conversation belong to `goal_id` (None: to no goal), with a log
        line on the goal it leaves and the one it joins."""
        before = self._goal_of(conversation_id)
        if before == goal_id:
            return
        await self._set_goal(conversation_id, goal_id)
        place = actor.model_copy(update={"conversation_id": conversation_id})
        if before is not None:
            await self._log(before, place, GoalLogKind.ATTACHED, "Conversation detached.")
        if goal_id is not None:
            await self._log(goal_id, place, GoalLogKind.ATTACHED, "Conversation attached.")

    async def checked(self, goal_id: str, now: datetime, recheck_days: float) -> Goal | None:
        """Takes the follow-up that is due: the next one is `recheck_days` later.
        None when there is none due any more (ended, answered, moved)."""
        async with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None or not self.check_due(goal, now):
                return None
            line = GoalLogEntry(
                at=now,
                author=GoalActor.AIOS,
                kind=GoalLogKind.CHECK,
                text="Follow-up check started.",
                trigger_id=goal.check_trigger_id,
            )
            return await self._goals.put(
                goal.model_copy(
                    update={
                        "next_check_at": now + timedelta(days=recheck_days),
                        "log": self._capped([*goal.log, line]),
                        "updated_at": now,
                    }
                )
            )

    async def stop_checks(self, goal_id: str, why: str) -> None:
        """No more follow-ups until it waits anew, with why in the log."""
        async with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None or goal.next_check_at is None:
                return
            now = self._clock.now()
            goal = self._logged(goal, GoalActor.aios(), GoalLogKind.CHECK, why, now)
            await self._goals.put(
                goal.model_copy(update={"next_check_at": None, "updated_at": now})
            )

    async def noticed_overdue(self, goal_id: str, now: datetime) -> Goal | None:
        """Stamps that its owner is told it is overdue; None when that was done
        already or it ended meanwhile, so the notice goes once."""
        async with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None or goal.state.ended or goal.overdue_noticed_at is not None:
                return None
            goal = self._logged(
                goal, GoalActor.aios(), GoalLogKind.OVERDUE, "Owner told it is overdue.", now
            )
            return await self._goals.put(
                goal.model_copy(update={"overdue_noticed_at": now, "updated_at": now})
            )

    @staticmethod
    def check_due(goal: Goal, now: datetime) -> bool:
        return (
            not goal.state.ended
            and goal.state is GoalState.WAITING
            and goal.next_check_at is not None
            and goal.next_check_at <= now
        )

    def _applied(
        self, goal: Goal, change: GoalChange
    ) -> tuple[Goal, list[tuple[GoalLogKind, str]]]:
        update: dict[str, Any] = {}
        lines: list[tuple[GoalLogKind, str]] = []
        for field in ("title", "done_when", "agent"):
            if change.given(field):
                value = getattr(change, field)
                value = value.strip() if isinstance(value, str) else value
                if field == "title" and not value:
                    continue
                value = value or (None if field == "agent" else "")
                if value != getattr(goal, field):
                    update[field] = value
                    lines.append((GoalLogKind.CHANGED, self._said(field, value)))
        if change.given("due_on") and change.due_on != goal.due_on:
            update["due_on"] = change.due_on
            update["overdue_noticed_at"] = None
            lines.append((GoalLogKind.CHANGED, self._said("due date", change.due_on)))
        if change.given("next_steps") and change.next_steps is not None:
            steps = self._steps(change.next_steps)
            if steps != goal.next_steps:
                update["next_steps"] = steps
                lines.append((GoalLogKind.NEXT_STEP, "Next: " + ("; ".join(steps) or "none")))
        if change.given("waiting_on") and change.waiting_on != goal.waiting_on:
            update["waiting_on"] = change.waiting_on
            wait = change.waiting_on
            lines.append(
                (
                    GoalLogKind.WAITING,
                    f"Waiting on {wait.on}, expected {wait.expected_at.isoformat()}."
                    if wait is not None
                    else "Waiting on nothing.",
                )
            )
            if wait is not None and not change.given("state") and not goal.state.ended:
                update["state"] = GoalState.WAITING
        if change.given("state") and change.state is not None and change.state != goal.state:
            update["state"] = change.state
        if "state" in update and update["state"] != goal.state:
            lines.append((GoalLogKind.STATE, f"{goal.state.value} → {update['state'].value}."))
        if change.note and change.note.strip():
            lines.append((GoalLogKind.NOTE, change.note.strip()))
        return goal.model_copy(update=update), lines

    @staticmethod
    def _timed(goal: Goal, before: Goal | None, now: datetime) -> Goal:
        """The follow-up time and the end stamp, from the state as it is now."""
        update: dict[str, Any] = {}
        if goal.state.ended:
            update["next_check_at"] = None
            update["ended_at"] = goal.ended_at or now
        else:
            update["ended_at"] = None
            if goal.state is GoalState.WAITING and goal.waiting_on is not None:
                started = before is None or before.state is not GoalState.WAITING
                moved = before is not None and before.waiting_on != goal.waiting_on
                if started or moved or goal.next_check_at is None:
                    update["next_check_at"] = goal.waiting_on.expected_at
            else:
                update["next_check_at"] = None
        return goal.model_copy(update=update)

    def _logged(
        self, goal: Goal, actor: GoalActor, kind: GoalLogKind, text: str, now: datetime
    ) -> Goal:
        place = self._links.of(actor.conversation_id)
        line = GoalLogEntry(
            at=now,
            author=actor.author,
            agent=actor.agent,
            kind=kind,
            text=text,
            conversation_id=place.conversation_id,
            trigger_id=place.trigger_id,
            workflow_run_id=place.workflow_run_id,
            workflow=place.workflow,
        )
        return goal.model_copy(update={"log": self._capped([*goal.log, line])})

    async def _log(self, goal_id: str, actor: GoalActor, kind: GoalLogKind, text: str) -> None:
        async with self._lock:
            goal = self._goals.get(goal_id)
            if goal is None:
                return
            now = self._clock.now()
            goal = self._logged(goal, actor, kind, text, now)
            await self._goals.put(goal.model_copy(update={"updated_at": now}))

    async def _attach_quietly(self, actor: GoalActor, goal: Goal) -> None:
        """A goal changed from a conversation that belongs to no goal yet comes to
        belong to it."""
        assert actor.conversation_id is not None
        conversation = self._resolver.get(actor.conversation_id) if self._resolver else None
        if conversation is None or conversation.hidden:
            return  # a quiet run's: attached by its follow-up if it reports
        if conversation.goal_id is None:
            await self.attach(actor.conversation_id, goal.id, actor)

    def _goal_of(self, conversation_id: str) -> str | None:
        if self._resolver is None:
            return None
        conversation = self._resolver.get(conversation_id)
        return conversation.goal_id if conversation is not None else None

    async def _set_goal(self, conversation_id: str, goal_id: str | None) -> None:
        if self._resolver is not None:
            await self._resolver.update(conversation_id, goal_id=goal_id)

    @staticmethod
    def _steps(steps: list[str]) -> list[str]:
        return [s.strip() for s in steps if s.strip()]

    @staticmethod
    def _capped(log: list[GoalLogEntry]) -> list[GoalLogEntry]:
        return log[-Goal.MAX_LOG :]

    @staticmethod
    def _said(field: str, value: Any) -> str:
        name = field.replace("_", " ")
        return f"{name.capitalize()}: {value}." if value not in (None, "") else f"{name} cleared."
