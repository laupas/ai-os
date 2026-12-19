import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.goals.goal import Goal
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.goals.goal_book import GoalBook
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class GoalOverdueNotice:
    """Tells a goal's owner, once, that its due date passed while it is not done or
    dropped: a fixed message, no agent turn, so it costs nothing and no budget holds
    it back. It goes where they get trigger runs (`ReachKind.RUNS`); for a team's
    goal, to each member.

    The goal is stamped before anyone is told (`GoalBook.noticed_overdue`), so a
    restart in between leaves someone untold rather than told twice. Moving the due
    date clears the stamp.
    """

    def __init__(
        self,
        goals: Collection[Goal],
        book: GoalBook,
        users: Collection[User],
        threads: ThreadOpener,
        timezone: Callable[[], str],
        public_url: str | None = None,
    ) -> None:
        self._goals = goals
        self._book = book
        self._users = users
        self._threads = threads
        self._timezone = timezone
        self._public_url = (public_url or "").rstrip("/")

    def overdue(self, now: datetime) -> list[Goal]:
        today = now.astimezone(ZoneInfo(self._timezone())).date()
        return self._goals.filter(
            lambda g: (
                not g.state.ended
                and g.due_on is not None
                and g.due_on < today
                and g.overdue_noticed_at is None
            )
        )

    async def send_due(self, now: datetime) -> None:
        for goal in self.overdue(now):
            stamped = await self._book.noticed_overdue(goal.id, now)
            if stamped is None:
                continue
            text = self._text(stamped)
            for user in self._owners(stamped):
                try:
                    await self._threads.open(user, text, kind=ReachKind.RUNS)
                except Exception:
                    log.exception("goal %s: could not tell %s it is overdue", goal.id, user.id)

    def _owners(self, goal: Goal) -> list[User]:
        if goal.owner_user_id is not None:
            user = self._users.get(goal.owner_user_id)
            return [user] if user is not None else []
        return self._users.filter(lambda u: goal.owner_team_id in u.team_ids)

    def _text(self, goal: Goal) -> str:
        assert goal.due_on is not None
        lines = [
            f"Overdue: {goal.title} was due on {goal.due_on.isoformat()} ({goal.state.value})."
        ]
        if goal.waiting_on is not None:
            lines.append(f"Waiting on: {goal.waiting_on.on}.")
        if goal.next_steps:
            lines.append(f"Next step: {goal.next_steps[0]}")
        if self._public_url:
            lines.append(f"{self._public_url}/#/goals/{goal.id}")
        return "\n".join(lines)
