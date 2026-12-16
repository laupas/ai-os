from dependency_injector import containers, providers

from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_extensions import BudgetExtensions
from aios.budgets.budget_gate import BudgetGate
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_messages import BudgetMessages
from aios.budgets.budget_notifier import BudgetNotifier
from aios.budgets.budget_policy import BudgetPolicy
from aios.budgets.budget_spend_check import BudgetSpendCheck
from aios.budgets.budget_trigger_gate import BudgetTriggerGate
from aios.budgets.budget_workflow_gate import BudgetWorkflowGate
from aios.budgets.ledgered_usage_sink import LedgeredUsageSink
from aios.budgets.turn_cost_estimate import TurnCostEstimate
from aios.conversations.thread_opener import ThreadOpener
from aios.imaging.image_price_list import ImagePriceList
from aios.usage.service_charges import ServiceCharges
from aios.usage.usage_log import UsageLog


class BudgetsContainer(containers.DeclarativeContainer):
    """Spending limits: a running total of the recorded usage, the check before a
    turn, a trigger run, a workflow run or a picture, and the notices."""

    config = providers.Dependency()  # a getter: `budgets` in aios.yaml as it is now
    agent_config = providers.Dependency()  # a getter: `agent`, for the subscription
    append_log = providers.Dependency()
    users = providers.Dependency()
    extensions_collection = providers.Dependency()
    notices = providers.Dependency()
    channels = providers.Dependency()
    owners = providers.Dependency(default=None)  # `OwnerNotice`
    languages = providers.Dependency()
    clock = providers.Dependency()
    ids = providers.Dependency()
    timezone = providers.Dependency()  # a getter

    estimated = providers.Callable(
        lambda agent: lambda: agent().auth == "subscription", agent_config
    )
    calendar = providers.Singleton(BudgetCalendar, clock=clock, timezone=timezone)
    usage_log = providers.Singleton(UsageLog, log=append_log)
    ledger = providers.Singleton(BudgetLedger, usage=usage_log, users=users, calendar=calendar)
    estimate = providers.Singleton(TurnCostEstimate, config=config)
    extensions = providers.Singleton(
        BudgetExtensions, extensions=extensions_collection, calendar=calendar, ids=ids
    )
    policy = providers.Singleton(
        BudgetPolicy, config=config, ledger=ledger, extensions=extensions, calendar=calendar
    )
    gate = providers.Singleton(BudgetGate, policy=policy, ledger=ledger, estimate=estimate)
    messages = providers.Singleton(BudgetMessages, estimated=estimated)
    notifier = providers.Singleton(
        BudgetNotifier,
        policy=policy,
        notices=notices,
        users=users,
        threads=providers.Singleton(ThreadOpener, channels=channels),
        owners=owners,
        messages=messages,
        languages=languages,
        calendar=calendar,
        config=config,
    )
    # What `MeteredAgentEngine` records into: the log, then the budgets.
    sink = providers.Singleton(
        LedgeredUsageSink, log_sink=usage_log, ledger=ledger, estimate=estimate, notifier=notifier
    )
    service_charges = providers.Singleton(ServiceCharges)
    image_prices = providers.Singleton(ImagePriceList, config=config)
    spend_check = providers.Singleton(BudgetSpendCheck, gate=gate)
    trigger_gate = providers.Singleton(BudgetTriggerGate, gate=gate)
    workflow_gate = providers.Singleton(BudgetWorkflowGate, gate=gate)
