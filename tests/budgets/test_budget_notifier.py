from datetime import timedelta

from aios.budgets.budget_notifier import BudgetNotifier
from aios.budgets.ledgered_usage_sink import LedgeredUsageSink
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.owner_notice import OwnerNotice
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.language import Language
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.users.default_groups import DefaultGroups
from aios.users.user_language import UserLanguage
from tests.budgets.budget_bench import BudgetBench


class Threads(ThreadOpener):
    def __init__(self) -> None:
        super().__init__(ChannelDirectory({}, []))
        self.opened: list[tuple[str, str, ReachKind]] = []

    async def open(self, user, title, channels=None, *, kind=ReachKind.RUNS, skip=None):  # type: ignore[no-untyped-def, override]
        self.opened.append((user.id, title, kind))
        return []


class Owners(OwnerNotice):
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, text: str) -> None:
        self.sent.append(text)


def _notified(bench: BudgetBench) -> tuple[Threads, Owners]:
    threads, owners = Threads(), Owners()
    notifier = BudgetNotifier(
        policy=bench.policy,
        notices=bench.notices,
        users=bench.users,
        threads=threads,
        owners=owners,
        messages=bench.messages,
        languages=UserLanguage(lambda: Language.EN),
        calendar=bench.calendar,
        config=lambda: bench.config,
    )
    bench.sink = LedgeredUsageSink(bench.log, bench.ledger, bench.estimate, notifier)
    return threads, owners


async def test_the_user_and_the_owners_are_warned_once_per_period() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    threads, owners = _notified(bench)
    await bench.spend(0.5)
    assert threads.opened == [] and owners.sent == []
    await bench.spend(0.35)  # 85%
    await bench.spend(0.05)  # 90%: already told
    assert len(threads.opened) == 1
    user_id, text, kind = threads.opened[0]
    assert (user_id, kind) == ("pascal", ReachKind.SYSTEM)
    assert "85% used" in text
    assert owners.sent == [
        "The budget user pascal, day is 85% used (last by Pascal): 0.85 of 1.00 USD."
    ]
    await bench.spend(0.2)  # used up: told once more
    assert len(threads.opened) == 2 and "used up" in threads.opened[1][1]
    assert len(owners.sent) == 2


async def test_a_restart_does_not_warn_again_but_the_next_period_does() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"pascal": BudgetLimit(day=1.0)})).setup()
    threads, _ = _notified(bench)
    await bench.spend(0.9)
    assert len(threads.opened) == 1
    restarted = BudgetBench(bench.config, over=bench)
    await restarted.users.load()
    await restarted.notices.load()
    again, _ = _notified(restarted)
    await restarted.spend(0.01)
    assert again.opened == []
    restarted.clock.advance(timedelta(days=1))
    await restarted.spend(0.85)
    assert len(again.opened) == 1


async def test_an_owner_whose_turn_it_was_hears_it_once_as_an_owner() -> None:
    bench = await BudgetBench(BudgetsConfig(users={"boss": BudgetLimit(day=1.0)})).setup()
    boss = User(id="boss", name="Boss", group_ids=[DefaultGroups.OWNER])
    await bench.users.put(boss)
    threads, owners = _notified(bench)
    await bench.spend(0.9, user=boss)
    assert threads.opened == []
    assert len(owners.sent) == 1
