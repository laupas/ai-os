import logging
from collections.abc import Callable
from datetime import datetime

from aios.config.goals_config import GoalsConfig
from aios.conversations.conversation_resolver import ConversationResolver
from aios.entities.goals.goal import Goal
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.goals.goal_book import GoalBook
from aios.goals.goal_check_prompt import GoalCheckPrompt
from aios.goals.goal_overdue_notice import GoalOverdueNotice
from aios.storage.collection import Collection
from aios.triggers.follow_up_source import FollowUpSource
from aios.triggers.trigger_run_log import TriggerRunLog

log = logging.getLogger(__name__)


class GoalFollowUps(FollowUpSource):
    """A waiting goal's follow-ups, run by the trigger loop as quiet trigger runs.

    When what a goal waits for was expected (`Goal.next_check_at`), the loop gets a
    trigger made for the moment, `goal:<id>`, never written to the configuration
    repository: quiet, with the goal's checklist (`GoalCheckPrompt`) as its prompt,
    for the goal's agent. It runs like any quiet trigger (`TriggerRunner`): held back
    by a used-up budget (skipped), silent when the agent calls `nothing_to_report`
    (quiet, nothing kept but the record), and otherwise opened where the user gets
    runs. Its records are the trigger's runs under that id.

    A goal's follow-up runs as its owner; a team's goal's as whoever made it, shared
    with the team, and only while they are in it (as a trigger's run). The check is
    taken before it starts (`GoalBook.checked`), which moves the next one on by
    `goals.recheck_days`: once per due time, across ticks and restarts. Ending the
    goal stops them.

    The overdue notice (`GoalOverdueNotice`) is sent from the same tick; it needs no
    agent turn.
    """

    def __init__(
        self,
        goals: Collection[Goal],
        book: GoalBook,
        users: Collection[User],
        teams: Collection[Team] | None,
        prompt: GoalCheckPrompt,
        runs: TriggerRunLog,
        resolver: ConversationResolver,
        config: Callable[[], GoalsConfig],
        overdue: GoalOverdueNotice | None = None,
        timezone: Callable[[], str] = lambda: "Europe/Zurich",
    ) -> None:
        self._goals = goals
        self._book = book
        self._users = users
        self._teams = teams
        self._prompt = prompt
        self._runs = runs
        self._resolver = resolver
        self._config = config
        self._overdue = overdue
        self._timezone = timezone

    async def due(self, now: datetime) -> list[Trigger]:
        if self._overdue is not None:
            try:
                await self._overdue.send_due(now)
            except Exception:
                log.exception("overdue goals could not be told")
        due = self._goals.filter(lambda g: GoalBook.check_due(g, now))
        return [self._trigger(goal) for goal in due]

    async def taken(self, trigger: Trigger, now: datetime) -> bool:
        goal_id = trigger.id.removeprefix(Goal.CHECK_PREFIX)
        goal = self._goals.get(goal_id)
        if goal is None:
            return False
        if goal.owner_team_id is not None:
            maker = self._users.get(goal.created_by)
            if maker is None or goal.owner_team_id not in maker.team_ids:
                await self._book.stop_checks(
                    goal.id,
                    "Follow-ups stopped: whoever made this team's goal is no longer in the team.",
                )
                return False
        return await self._book.checked(goal.id, now, self._config().recheck_days) is not None

    async def finished(self, trigger: Trigger) -> None:
        """A check that reported leaves a conversation: it belongs to the goal."""
        [run] = self._runs.of(trigger.id, 1) or [None]
        if run is not None and run.conversation_id is not None:
            await self._resolver.update(
                run.conversation_id, goal_id=trigger.id.removeprefix(Goal.CHECK_PREFIX)
            )

    def _trigger(self, goal: Goal) -> Trigger:
        assert goal.next_check_at is not None
        user_id = goal.owner_user_id or goal.created_by
        return Trigger(
            id=goal.check_trigger_id,
            title=f"Goal: {goal.title}",
            prompt=self._prompt.build(goal, self._owner_label(goal)),
            once_at=goal.next_check_at,
            timezone=self._timezone(),
            user_id=user_id,
            agent=goal.agent,
            team_id=goal.owner_team_id,
            quiet=True,
        )

    def _owner_label(self, goal: Goal) -> str:
        if goal.owner_user_id is not None:
            user = self._users.get(goal.owner_user_id)
            return user.name if user is not None else goal.owner_user_id
        team = self._teams.get(goal.owner_team_id) if self._teams is not None else None
        return f"the team {team.name if team is not None else goal.owner_team_id}"
