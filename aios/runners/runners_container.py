from dependency_injector import containers, providers

from aios.engine.session_files import SessionFiles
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
    api_tokens = providers.Dependency()
    agents = providers.Dependency()
    audience = providers.Dependency()
    clock = providers.Dependency()
    skills_dir = providers.Dependency()
    wait_seconds = providers.Dependency(default=lambda: 0)  # a getter
    claude_dir = providers.Dependency(default=None)
    repo_dir = providers.Dependency()

    sessions = providers.Singleton(SessionFiles, config_dir=claude_dir, cwd=repo_dir)

    registry = providers.Singleton(RunnerRegistry)
    selector = providers.Singleton(
        RunnerSelector,
        runners=runners,
        registry=registry,
        audience=audience,
        wait_seconds=wait_seconds,
    )
    sealer = providers.Singleton(CredentialSealer)
    join = providers.Singleton(
        RunnerJoin, runners=runners, tokens=api_tokens, registry=registry, clock=clock
    )
    placement = providers.Singleton(
        RunnerPlacement,
        agents=agents,
        selector=selector,
        sealer=sealer,
        skills=providers.Singleton(SkillBundle, skills_dir=skills_dir),
        sessions=sessions,
    )
