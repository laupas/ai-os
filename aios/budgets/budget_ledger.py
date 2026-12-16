import asyncio
import itertools
from collections import defaultdict
from datetime import date, timedelta

from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_reservation import BudgetReservation
from aios.entities.budgets.budget_period import BudgetPeriod
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.usage.turn_usage import TurnUsage
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.usage.usage_log import UsageLog


class BudgetLedger:
    """What has been spent per user, group, agent and trigger, per local day, kept
    in memory so a budget check reads no file. Filled once from the usage log (this
    month and the last) and then from each turn as it is recorded
    (`LedgeredUsageSink`), so it counts exactly what the Usage page counts.

    It also holds what running turns have reserved (`reserve`), so several turns
    started together near a limit cannot all pass the check. Everything runs on the
    event loop: a check and its reservation, with no await between them, cannot be
    interleaved with another turn's."""

    def __init__(self, usage: UsageLog, users: Collection[User], calendar: BudgetCalendar) -> None:
        self._usage = usage
        self._users = users
        self._calendar = calendar
        self._spent: dict[tuple[BudgetScope, str], dict[date, float]] = defaultdict(
            lambda: defaultdict(float)
        )
        self._reservations: dict[int, BudgetReservation] = {}
        self._ids = itertools.count(1)
        self._loaded = False
        self._lock = asyncio.Lock()
        self._oldest = date.min
        self._arrived: list[TurnUsage] | None = None

    async def ready(self) -> None:
        """Reads the usage log once, the first time a budget is checked. A turn
        recorded while it reads is counted once, whether the read saw it or not."""
        if self._loaded:
            return
        async with self._lock:
            if self._loaded:
                return
            self._arrived = []
            today = self._calendar.today()
            start = self._first_kept(today)
            read = await self._usage.read(start, today)
            seen = {self._identity(t) for t in read}
            for turn in read + [t for t in self._arrived if self._identity(t) not in seen]:
                self._add(turn)
            self._arrived = None
            self._oldest = start
            self._loaded = True

    def add(self, turn: TurnUsage) -> None:
        """A turn just recorded in the usage log. Before `ready` it is left to the
        log, which `ready` reads."""
        if not self._loaded:
            if self._arrived is not None:
                self._arrived.append(turn)
            return
        self._add(turn)
        self._prune()

    def spent(self, scope: BudgetScope, target: str, period: BudgetPeriod) -> float:
        today = self._calendar.today()
        start = period.start_of(today)
        days = self._spent.get((scope, target), {})
        return sum(usd for day, usd in days.items() if start <= day <= today)

    def reserved(self, scope: BudgetScope, target: str) -> float:
        key = (scope, target)
        return sum(r.usd for r in self._reservations.values() if key in r.keys)

    def reserve(self, keys: list[tuple[BudgetScope, str]], usd: float) -> BudgetReservation:
        reservation = BudgetReservation(id=next(self._ids), keys=keys, usd=usd)
        self._reservations[reservation.id] = reservation
        return reservation

    def release(self, reservation: BudgetReservation) -> None:
        self._reservations.pop(reservation.id, None)

    @staticmethod
    def keys_of(turn: TurnUsage, group_ids: list[str]) -> list[tuple[BudgetScope, str]]:
        keys = [(BudgetScope.USER, turn.user_id), (BudgetScope.AGENT, turn.agent)]
        keys += [(BudgetScope.GROUP, g) for g in group_ids]
        if turn.trigger_id:
            keys.append((BudgetScope.TRIGGER, turn.trigger_id))
        return keys

    def _add(self, turn: TurnUsage) -> None:
        usd = turn.total_usd
        if usd <= 0:
            return
        day = self._calendar.day_of(turn.at)
        for key in self.keys_of(turn, self._groups_of(turn)):
            self._spent[key][day] += usd

    @staticmethod
    def _identity(turn: TurnUsage) -> tuple[object, ...]:
        return (turn.at, turn.user_id, turn.conversation_id, turn.total_usd)

    def _groups_of(self, turn: TurnUsage) -> list[str]:
        if turn.group_ids:
            return turn.group_ids
        user = self._users.get(turn.user_id)  # a record from before 2.41.0
        return list(user.group_ids) if user is not None else []

    def _prune(self) -> None:
        start = self._first_kept(self._calendar.today())
        if start <= self._oldest:
            return
        for days in self._spent.values():
            for day in [d for d in days if d < start]:
                del days[day]
        self._oldest = start

    @staticmethod
    def _first_kept(today: date) -> date:
        """The first of last month: enough for any period, and for a clock that
        steps back over midnight."""
        return (today.replace(day=1) - timedelta(days=1)).replace(day=1)
