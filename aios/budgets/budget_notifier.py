import hashlib
import logging
from collections.abc import Callable

from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_level import BudgetLevel
from aios.budgets.budget_messages import BudgetMessages
from aios.budgets.budget_policy import BudgetPolicy
from aios.budgets.budget_status import BudgetStatus
from aios.channels.owner_notice import OwnerNotice
from aios.config.budgets_config import BudgetsConfig
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.budgets.budget_notice import BudgetNotice
from aios.entities.usage.turn_usage import TurnUsage
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.default_groups import DefaultGroups
from aios.users.user_language import UserLanguage

log = logging.getLogger(__name__)

KEPT_DAYS = 62


class BudgetNotifier:
    """Tells people when a turn's cost took a budget past `warn_at`, or used it up:
    the turn's user, where they chose to get ai-os's notices, and the owners. Once
    per budget, period and level, also across a restart (`budget-notices`); an
    owner whose own turn it was hears it once, as an owner. Best effort: a notice
    that cannot be sent is logged and never fails the turn."""

    def __init__(
        self,
        policy: BudgetPolicy,
        notices: Collection[BudgetNotice],
        users: Collection[User],
        threads: ThreadOpener,
        owners: OwnerNotice | None,
        messages: BudgetMessages,
        languages: UserLanguage,
        calendar: BudgetCalendar,
        config: Callable[[], BudgetsConfig],
    ) -> None:
        self._policy = policy
        self._notices = notices
        self._users = users
        self._threads = threads
        self._owners = owners
        self._messages = messages
        self._languages = languages
        self._calendar = calendar
        self._config = config

    async def after(self, turn: TurnUsage) -> None:
        if turn.total_usd <= 0:
            return
        user = self._users.get(turn.user_id)
        warn_at = self._config().warn_at
        for status in self._policy.statuses(user, turn.agent, turn.trigger_id):
            level = self._level(status, warn_at)
            if level is None:
                continue
            key = f"{status.key}:{level}"
            notice_id = hashlib.sha256(key.encode()).hexdigest()[:32]
            if self._notices.get(notice_id) is not None:
                continue
            await self._notices.put(BudgetNotice(id=notice_id, key=key, at=self._calendar.now()))
            try:
                await self._tell(status, level, user)
            except Exception:
                log.exception("could not tell about the budget %s", status.label())
        await self._sweep()

    @staticmethod
    def _level(status: BudgetStatus, warn_at: float) -> BudgetLevel | None:
        if status.fraction >= 1.0:
            return BudgetLevel.EXHAUSTED
        if status.fraction >= warn_at:
            return BudgetLevel.WARNING
        return None

    async def _tell(self, status: BudgetStatus, level: BudgetLevel, user: User | None) -> None:
        owner = user is not None and DefaultGroups.OWNER in user.group_ids
        if user is not None and not owner:
            language = self._languages.of(user)
            text = (
                self._messages.refused(status, language)
                if level is BudgetLevel.EXHAUSTED
                else self._messages.warning(status, language)
            )
            await self._threads.open(user, text, kind=ReachKind.SYSTEM)
        if self._owners is not None:
            await self._owners.send(
                self._messages.for_owners(status, user.name if user is not None else None)
            )

    async def _sweep(self) -> None:
        """Forgets notices of periods long over."""
        cutoff = self._calendar.now().timestamp() - KEPT_DAYS * 86400
        for notice in self._notices.filter(lambda n: n.at.timestamp() < cutoff):
            await self._notices.delete(notice.id)
