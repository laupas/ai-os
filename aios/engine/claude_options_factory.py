from collections.abc import Callable
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_grant_rule import DELEGATE_TOOLS, REMOTE_DELEGATE_TOOL, SWITCHED_TOOLS
from aios.agents.agent_tracker import AgentTracker
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.approvals.host_scope import HOST_TOOLS
from aios.config.agent_config import AgentConfig
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_relay import ConnectorRelay
from aios.engine.agent_definitions_builder import AgentDefinitionsBuilder
from aios.engine.agent_engine import ProgressCallback
from aios.engine.claude_credentials import ClaudeCredentials
from aios.engine.host_run import HostRun
from aios.engine.system_prompt_builder import SystemPromptBuilder
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.engine.turn_deadline import TurnDeadline
from aios.engine.turn_request import TurnRequest
from aios.entities.runners.host_access import HostAccess
from aios.steering.steering_hook import SteeringHook
from aios.steering.steering_inbox import SteeringInbox
from aios.steering.steering_note import SteeringNote
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.tool_context import ToolContext
from aios.tools.tool_permits import ToolPermits
from aios.users.audience import Audience


class ClaudeOptionsFactory:
    """Builds the SDK options for one turn.

    Agents come from the agent catalog (`agents=`), never from `.claude/agents`;
    skills load from `.claude/skills` through `setting_sources=["project"]`, filtered
    to those an enabled agent may use. `allowed_tools` stays empty on purpose: every
    tool call goes through the permission gate, which knows which agent is calling.

    Only what is available to the turn's user is there at all: its main agent (the
    orchestrator is everyone's), the subagents offered, and the connectors passed.
    Connectors carry the sign-in of the turn's user (`ConnectorCatalog.servers`): a
    trigger's run is a turn of the trigger's user, so it uses their account too.

    The main thread is the orchestrator, or the agent the conversation was started
    with; subagents are offered only to a main agent that may delegate.

    Background tasks are switched off. The CLI runs a subagent in the background
    unless told otherwise, and a turn ends when the main thread stops writing: the
    session closes, `can_use_tool` goes with it, and every call the subagent makes
    after that fails with "Stream closed". The user is told a result will follow
    and nothing ever does.

    Each message from the CLI must fit `MAX_MESSAGE_BYTES`. The SDK's default is
    1 MB, and a tool result with pictures (a connector showing scanned pages) is
    larger: the turn would fail with "JSON message exceeded maximum buffer size".

    The CLI's own subagents (general-purpose, Explore, Plan, fork, ...) are switched
    off too. The CLI starts a subagent without asking `can_use_tool`, and one that is
    not in the agent catalog is refused its first tool call by the grant rule. A Task
    call without `subagent_type` got general-purpose and failed that way; now the CLI
    answers it with the agents that are there.

    On a runner (`host`), subagents would run on that computer under the turn's
    one scope, so the turn hands work on only in the sandbox, where that scope
    gives them nothing beyond its folder. The connectors, with their secrets and
    sign-ins, stay here: the turn's agents' own are relayed (`ConnectorRelay`), and run in
    this process like ai-os's own tools, whatever computer the CLI runs on. It gets
    Bash when its scope offers it.

    A turn that answers a person's message (`TurnRequest.steerable`) takes the
    messages that person sends meanwhile, each time a tool call ends (`SteeringHook`).
    """

    ENV = {
        "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
        "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "1",
        "CLAUDE_CODE_FORK_SUBAGENT": "0",
    }
    MAX_MESSAGE_BYTES = 32 * 1024 * 1024

    def __init__(
        self,
        agent_config: Callable[[], AgentConfig],
        repo_dir: Path,
        prompts: SystemPromptBuilder,
        tool_server: AiosToolServer,
        gate: ToolPermissionGate,
        agents: AgentCatalog,
        connectors: ConnectorCatalog,
        definitions: AgentDefinitionsBuilder,
        credentials: ClaudeCredentials,
        audience: Audience,
        relay: ConnectorRelay | None = None,
        steering: SteeringInbox | None = None,
        steering_note: SteeringNote | None = None,
    ) -> None:
        self._relay = relay
        self._steering = steering
        self._steering_note = steering_note or SteeringNote()
        self._config = agent_config
        self._repo_dir = Path(repo_dir)
        self._prompts = prompts
        self._tool_server = tool_server
        self._gate = gate
        self._audience = audience
        self._agents = agents
        self._connectors = connectors
        self._definitions = definitions
        self._credentials = credentials

    def create(
        self,
        request: TurnRequest,
        resume: str | None,
        deadline: TurnDeadline | None = None,
        host: HostRun | None = None,
        progress: ProgressCallback | None = None,
    ) -> ClaudeAgentOptions:
        context = ToolContext(
            conversation_id=request.conversation.id,
            user=request.user,
            binding=request.binding,
            host=host.scope if host else None,
            slot=request.slot,
            deadline=deadline,
            progress=progress,
            steerable=request.steerable and self._steering is not None,
        )
        main = self._agents.main(request.conversation.agent)
        user = request.user
        if main.id != AgentCatalog.ORCHESTRATOR and not self._audience.includes(
            user, main.available_to
        ):
            raise AgentUnavailableError(f"the agent {main.id} is not available to {user.name}")
        servers = {
            name: config
            for name, config in self._connectors.servers(user).items()
            if self._connectors.available_to(name, user, self._audience)
        }
        delegating = self._definitions.delegates_work(main)
        config = self._config()
        tools = list(config.builtin_tools)
        permits = ToolPermits()
        if host is not None:
            # Subagents run on the runner too, under the turn's one scope: only in
            # the sandbox, where that scope gives them nothing they lack here.
            delegating = delegating and host.scope.access is HostAccess.SANDBOX
            granted = set(main.connectors)
            if delegating:
                granted |= {c for d in self._definitions.delegates_for(user) for c in d.connectors}
            servers = self._relayed(granted, servers, permits)
            if not delegating:
                tools = [t for t in tools if t not in DELEGATE_TOOLS]
            if host.scope.shell:
                tools += list(HOST_TOOLS)
        agents = self._definitions.build(user, request.conversation.id) if delegating else {}
        tracker = AgentTracker(main.name, offered=agents)
        # Only an agent that hands work on sees run_remote_agent; the grant rule
        # refuses it to the others anyway, and offered, it misleads them. The same
        # for propose_skill when no agent of the turn may propose. It is left in
        # when only a subagent may: hiding it here hides it from the whole session.
        hidden = [] if delegating else [REMOTE_DELEGATE_TOOL]
        turn_agents = [main, *(self._definitions.delegates_for(user) if delegating else [])]
        if not any(self._definitions.proposes_skills(a) for a in turn_agents):
            hidden += [AiosToolServer.TOOL_PREFIX + name for name in SWITCHED_TOOLS]
        options = ClaudeAgentOptions(
            system_prompt=self._prompts.build(request),
            cwd=str(self._repo_dir),
            setting_sources=["project"],
            tools=tools,
            allowed_tools=[],
            disallowed_tools=hidden,
            agents=agents,
            skills=self._definitions.skills(main, delegating, user),
            mcp_servers={
                **servers,  # type: ignore[dict-item]
                AiosToolServer.SERVER_NAME: self._tool_server.build(context, permits),
            },
            # Only our servers: never MCP connectors of whichever account runs this.
            strict_mcp_config=True,
            hooks=self._hooks(request, tracker, main.name, progress),  # type: ignore[arg-type]
            can_use_tool=self._gate.for_context(
                context, tracker, permits, deadline, host.paths if host else None
            ),
            permission_mode="default",
            env={**self.ENV, **self._credentials.env()},
            resume=resume,
            model=main.model or config.model,
            # Partial messages let a channel show the reply while it is written.
            include_partial_messages=True,
            max_buffer_size=self.MAX_MESSAGE_BYTES,
        )
        return host.adapt(options) if host is not None else options

    def _hooks(
        self,
        request: TurnRequest,
        tracker: AgentTracker,
        main: str,
        progress: ProgressCallback | None,
    ) -> dict[str, Any]:
        hooks: dict[str, Any] = dict(tracker.hooks())
        if request.steerable and self._steering is not None:
            steering = SteeringHook(
                self._steering,
                self._steering_note,
                request.conversation.id,
                request.user.id,
                tracker,
                progress,
                # Work handed on in the same conversation (`run_remote_agent`): what
                # it takes is told to the turn that handed it on.
                delegate=None if request.own_history else main,
            )
            hooks.update(steering.hooks())
        return hooks

    def _relayed(
        self, granted: set[str], servers: dict[str, Any], permits: ToolPermits
    ) -> dict[str, Any]:
        """The connectors granted to the agents of a turn on a runner (its main
        agent, and its subagents where they run there too), each as a relay; none
        without one."""
        if self._relay is None:
            return {}
        return {
            name: self._relay.server(name, config, permits)
            for name, config in servers.items()
            if name in granted
        }
