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

    log = providers.Singleton(UsageLog, log=append_log)
    metered_engine = providers.Singleton(MeteredAgentEngine, inner=engine, usage=log, clock=clock)
    statistics = providers.Singleton(
        UsageStatistics,
        usage=log,
        users=users,
        conversations=conversations,
        triggers=triggers,
        memories=memories,
        timezone=timezone,
    )
