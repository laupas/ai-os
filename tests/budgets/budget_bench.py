from datetime import UTC, datetime

from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_extensions import BudgetExtensions
from aios.budgets.budget_gate import BudgetGate
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_messages import BudgetMessages
from aios.budgets.budget_policy import BudgetPolicy
from aios.budgets.ledgered_usage_sink import LedgeredUsageSink
from aios.budgets.turn_cost_estimate import TurnCostEstimate
from aios.common.id_generator import IdGenerator
from aios.config.budgets_config import BudgetsConfig
from aios.entities.budgets.budget_extension import BudgetExtension
from aios.entities.budgets.budget_notice import BudgetNotice
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_usage import TurnUsage
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.usage.usage_log import UsageLog
from tests.fakes.set_clock import SetClock


class BudgetBench:
    """The budgets over in-memory storage, with a clock that stands still, in
    Europe/Zurich, and `config` to change between steps."""

    def __init__(
        self, config: BudgetsConfig | None = None, over: "BudgetBench | None" = None
    ) -> None:
        """`over`: a bench whose data and clock this one shares, as ai-os restarted."""
        self.config = config or BudgetsConfig()
        self.clock = over.clock if over else SetClock(datetime(2026, 12, 15, 12, 0, tzinfo=UTC))
        self.store = over.store if over else InMemoryDocumentStore()
        self.log = over.log if over else UsageLog(InMemoryAppendLog())
        self.users: Collection[User] = Collection(
            CollectionDefinition(name="users", entity=User), self.store
        )
        self.extensions_collection: Collection[BudgetExtension] = Collection(
            CollectionDefinition(name="budget-extensions", entity=BudgetExtension), self.store
        )
        self.notices: Collection[BudgetNotice] = Collection(
            CollectionDefinition(name="budget-notices", entity=BudgetNotice), self.store
        )
        self.calendar = BudgetCalendar(self.clock, lambda: "Europe/Zurich")
        self.ledger = BudgetLedger(self.log, self.users, self.calendar)
        self.estimate = TurnCostEstimate(lambda: self.config)
        self.extensions = BudgetExtensions(self.extensions_collection, self.calendar, IdGenerator())
        self.policy = BudgetPolicy(lambda: self.config, self.ledger, self.extensions, self.calendar)
        self.gate = BudgetGate(self.policy, self.ledger, self.estimate)
        self.messages = BudgetMessages(lambda: False)
        self.sink = LedgeredUsageSink(self.log, self.ledger, self.estimate)
        self.pascal = User(id="pascal", name="Pascal", group_ids=["family"])
        self.anna = User(id="anna", name="Anna", group_ids=["family"])

    async def setup(self) -> "BudgetBench":
        await self.users.put(self.pascal)
        await self.users.put(self.anna)
        return self

    def turn(
        self,
        usd: float,
        user: User | None = None,
        agent: str = "orchestrator",
        trigger_id: str | None = None,
        at: datetime | None = None,
    ) -> TurnUsage:
        who = user or self.pascal
        return TurnUsage(
            at=at or self.clock.now(),
            user_id=who.id,
            conversation_id="c",
            channel="web",
            agent=agent,
            trigger_id=trigger_id,
            metrics=TurnMetrics(cost_usd=usd),
            group_ids=list(who.group_ids),
        )

    async def spend(self, usd: float, **kwargs: object) -> None:
        await self.sink.record(self.turn(usd, **kwargs))  # type: ignore[arg-type]
