from dependency_injector import containers, providers

from aios.admission.admitting_agent_engine import AdmittingAgentEngine
from aios.admission.load_board import LoadBoard
from aios.admission.turn_admission import TurnAdmission


class AdmissionContainer(containers.DeclarativeContainer):
    """How many turns run here at once, and the engine that waits for a slot."""

    agent_config = providers.Dependency()  # a getter: aios.yaml as it is now
    engine = providers.Dependency()
    agents = providers.Dependency()
    clock = providers.Dependency()
    runners = providers.Dependency()
    runner_registry = providers.Dependency()
    runner_selector = providers.Dependency(default=None)

    admission = providers.Singleton(
        TurnAdmission,
        limit=providers.Callable(lambda c: lambda: c().max_parallel_turns, agent_config),
        max_queued=providers.Callable(lambda c: lambda: c().max_queued_turns, agent_config),
    )
    engine_with_admission = providers.Singleton(
        AdmittingAgentEngine,
        inner=engine,
        admission=admission,
        agents=agents,
        clock=clock,
        selector=runner_selector,
        overflow_after=providers.Callable(
            lambda c: lambda: c().overflow_after_seconds, agent_config
        ),
    )
    load_board = providers.Singleton(
        LoadBoard,
        admission=admission,
        runners=runners,
        registry=runner_registry,
        selector=runner_selector,
    )
