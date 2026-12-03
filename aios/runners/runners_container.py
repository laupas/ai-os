from dependency_injector import containers, providers

from aios.runners.credential_sealer import CredentialSealer
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_placement import RunnerPlacement
from aios.runners.runner_registry import RunnerRegistry
from aios.runners.runner_selector import RunnerSelector
from aios.runners.skill_bundle import SkillBundle


class RunnersContainer(containers.DeclarativeContainer):
    """Runners: computers that run agents for ai-os. The delegation to them
    (`RunnerDelegation`) needs the engine, so it is composed after it."""

    runners = providers.Dependency()
    agents = providers.Dependency()
    audience = providers.Dependency()
    clock = providers.Dependency()
    skills_dir = providers.Dependency()

    registry = providers.Singleton(RunnerRegistry)
    selector = providers.Singleton(
        RunnerSelector, runners=runners, registry=registry, audience=audience
    )
    sealer = providers.Singleton(CredentialSealer)
    join = providers.Singleton(RunnerJoin, runners=runners, registry=registry, clock=clock)
    placement = providers.Singleton(
        RunnerPlacement,
        agents=agents,
        selector=selector,
        sealer=sealer,
        skills=providers.Singleton(SkillBundle, skills_dir=skills_dir),
    )
