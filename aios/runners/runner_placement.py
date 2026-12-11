import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from importlib.metadata import version

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.host_scope import HOST_TOOLS, HostScope
from aios.engine.host_placement import HostPlacement
from aios.engine.host_run import HostRun
from aios.engine.turn_request import TurnRequest
from aios.entities.agents.agent import Agent
from aios.entities.runners.runner import Runner
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.runner_host_run import RunnerHostRun
from aios.runners.runner_link import RunnerLink
from aios.runners.runner_selector import RunnerSelector
from aios.runners.skill_bundle import SkillBundle

log = logging.getLogger(__name__)


class RunnerPlacement(HostPlacement):
    """Puts a turn whose main agent has `runs_on` on a runner that fits, with the
    lower of the agent's and the runner's host access. Bash is offered when the
    agent was granted it and, where it must run sandboxed, the runner can.

    The run's folder is per conversation and agent, so the session the CLI keeps
    there can be continued next time."""

    def __init__(
        self,
        agents: AgentCatalog,
        selector: RunnerSelector,
        sealer: CredentialSealer,
        skills: SkillBundle,
    ) -> None:
        self._agents = agents
        self._selector = selector
        self._sealer = sealer
        self._skills = skills
        self._sdk_version = version("claude-agent-sdk")

    @asynccontextmanager
    async def placed(
        self, request: TurnRequest, on_wait: Callable[[str], Awaitable[None]] | None = None
    ) -> AsyncIterator[HostRun | None]:
        main = self._agents.main(request.conversation.agent)
        if not main.remote:
            yield None
            return
        run_id = uuid.uuid4().hex
        runner, link = await self._selector.acquire(main, request.user, run_id, on_wait)
        try:
            yield self._run(request, main, runner, link, run_id)
        finally:
            link.release(run_id)

    def _run(
        self, request: TurnRequest, main: Agent, runner: Runner, link: RunnerLink, run_id: str
    ) -> HostRun:
        access = main.host_access.at_most(runner.max_host_access)
        key = RunnerLink.key_of(request.conversation.id, main.id)
        granted_shell = any(t in main.builtin_tools for t in HOST_TOOLS)
        scope = HostScope(
            runner=runner.id,
            access=access,
            workdir=link.workdir(key),
            read_roots=list(runner.read_roots),
            write_roots=list(runner.write_roots),
            shell=granted_shell and (link.sandbox or not access.sandboxed),
        )
        log.info(
            "turn of %s for %s placed on runner %s (%s%s)",
            main.id,
            request.user.name,
            runner.id,
            access.value,
            ", Bash" if scope.shell else "",
        )
        return RunnerHostRun(
            runner, link, scope, key, self._sealer, self._skills, self._sdk_version, run_id
        )
