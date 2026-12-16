from dependency_injector import containers, providers

from aios.usage.metered_agent_engine import MeteredAgentEngine
from aios.usage.usage_log import UsageLog
from aios.usage.usage_statistics import UsageStatistics


class UsageContainer(containers.DeclarativeContainer):
    """Statistics: every turn's usage, recorded around the engine, and the reports."""

    append_log = providers.Dependency()
    clock = providers.Dependency()
    engine = providers.Dependency()
    users = providers.Dependency()
    conversations = providers.Dependency()
    triggers = providers.Dependency()
    memories = providers.Dependency()
    timezone = providers.Dependency()  # a getter
    sink = providers.Dependency(default=None)  # a `UsageSink` after the log: budgets
    charges = providers.Dependency(default=None)  # `ServiceCharges`: pictures
    estimated = providers.Dependency(default=lambda: False)  # a getter: a subscription

    log = providers.Singleton(UsageLog, log=append_log)
    metered_engine = providers.Singleton(
        MeteredAgentEngine,
        inner=engine,
        usage=providers.Callable(lambda sink, log: sink or log, sink, log),
        clock=clock,
        charges=charges,
        estimated=estimated,
    )
    statistics = providers.Singleton(
        UsageStatistics,
        usage=log,
        users=users,
        conversations=conversations,
        triggers=triggers,
        memories=memories,
        timezone=timezone,
    )
