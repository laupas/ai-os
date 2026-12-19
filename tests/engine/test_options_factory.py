from datetime import UTC, datetime

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport import Transport

from aios.approvals.host_paths import HostPaths
from aios.approvals.host_scope import HostScope
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.config.agent_config import AgentConfig
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.connectors.connector_relay import ConnectorRelay
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.engine.agent_definitions_builder import AgentDefinitionsBuilder
from aios.engine.claude_credentials import ClaudeCredentials
from aios.engine.claude_options_factory import ClaudeOptionsFactory
from aios.engine.host_run import HostRun
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.engine.system_prompt_builder import SystemPromptBuilder
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.engine.turn_request import TurnRequest
from aios.entities.agents.agent import Agent
from aios.entities.connectors.connector import Connector
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.runners.host_access import HostAccess
from aios.entities.users.user import User
from aios.steering.steer import Steer
from aios.steering.steering_inbox import SteeringInbox
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tools.aios_tool_server import AiosToolServer
from tests.agents.agent_world import AgentWorld
from tests.fakes.fake_clock import FakeClock
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World


class FixedResolver:
    """Answers `value_of` from a dict, as the variables and environment would."""

    def __init__(self, values: dict[str, str]) -> None:
        self._values = values

    def value_of(self, name: str) -> str | None:
        return self._values.get(name)


async def _options(  # type: ignore[no-untyped-def]
    tmp_path,
    agent: str | None,
    auth: str = "subscription",
    host: HostRun | None = None,
    relay: ConnectorRelay | None = None,
    helper: bool = False,
    steering: SteeringInbox | None = None,
    steerable: bool = False,
    own_history: bool = True,
):
    w = AgentWorld(tmp_path)
    await w.add_gcal()
    await w.connector_store.put(Connector(id="drive", config={"type": "http", "url": "https://d"}))
    await w.agents.save(
        Agent(id="local", description="d", prompt="p", runs_on=["mac"], connectors={"gcal": None})
    )
    if helper:
        await w.agents.save(
            Agent(
                id="helper",
                description="d",
                prompt="p",
                connectors={"drive": None},
                available_to=["everyone"],
            )
        )
    world = await World().setup()
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), InMemoryDocumentStore()
    )
    factory = ClaudeOptionsFactory(
        lambda: AgentConfig(model="opus"),
        tmp_path,
        SystemPromptBuilder(
            w.agents, FakeClock(), lambda: "Europe/Zurich", MemoryPromptSection(memories)
        ),
        AiosToolServer([]),
        ToolPermissionGate(RuleBasedApprovalPolicy([]), world.approval_service),
        w.agents,
        w.connectors,
        AgentDefinitionsBuilder(
            w.agents, w.connectors, ConnectorStatusBoard(FakeClock()), OpenAudience()
        ),
        ClaudeCredentials(
            lambda: auth,  # type: ignore[arg-type]
            FixedResolver({"CLAUDE_CODE_OAUTH_TOKEN": "oauth", "ANTHROPIC_API_KEY": "key"}),  # type: ignore[arg-type]
        ),
        OpenAudience(),
        relay,
        steering,
    )
    now = datetime.now(UTC)
    conversation = Conversation(id="c", agent=agent, created_at=now, updated_at=now)
    return factory.create(
        TurnRequest(
            conversation=conversation,
            user=User(id="u", name="P"),
            binding=ChannelBinding(channel="web", address="a", thread="t"),
            text="hi",
            steerable=steerable,
            own_history=own_history,
        ),
        None,
        host=host,
    )


class _SamePaths(HostPaths):
    async def resolve(self, paths: list[str]) -> list[str]:
        return paths


class _Host(HostRun):
    """A runner that keeps the options as they are."""

    def __init__(self, access: HostAccess = HostAccess.SANDBOX) -> None:
        self._access = access

    @property
    def scope(self) -> HostScope:
        return HostScope(runner="mac", access=self._access, workdir="/w")

    @property
    def paths(self) -> HostPaths:
        return _SamePaths()

    def adapt(self, options: ClaudeAgentOptions) -> ClaudeAgentOptions:
        return options

    def transport(self, options: ClaudeAgentOptions) -> Transport:
        raise NotImplementedError


async def test_on_a_runner_only_the_agents_own_connectors_are_relayed(tmp_path) -> None:
    relay = ConnectorRelay(ConnectorClientOpener())
    options = await _options(tmp_path, "local", host=_Host(), relay=relay)
    servers = options.mcp_servers
    assert isinstance(servers, dict) and set(servers) == {"gcal", "aios"}
    assert servers["gcal"]["type"] == "sdk" and servers["gcal"]["name"] == "gcal"
    assert options.agents == {}


async def test_on_a_runner_without_a_relay_no_connector_goes_along(tmp_path) -> None:
    options = await _options(tmp_path, "local", host=_Host())
    assert set(options.mcp_servers) == {"aios"}  # type: ignore[arg-type]


async def test_in_ai_os_the_connectors_run_as_they_are(tmp_path) -> None:
    relay = ConnectorRelay(ConnectorClientOpener())
    options = await _options(tmp_path, None, relay=relay)
    servers = options.mcp_servers
    assert isinstance(servers, dict) and servers["gcal"] == {"command": "npx"}
    assert servers["drive"]["type"] == "http"


async def test_the_orchestrator_runs_the_turn_and_offers_the_agents(tmp_path) -> None:
    options = await _options(tmp_path, None)
    assert set(options.agents or {}) == {"calendar", "messenger"}
    assert str(options.system_prompt).startswith("You orchestrate.")
    assert options.model == "opus" and options.allowed_tools == []


async def test_subagents_run_in_the_turn_not_in_the_background(tmp_path) -> None:
    options = await _options(tmp_path, None)
    assert options.env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] == "1"


async def test_only_catalog_agents_are_offered_not_the_clis_own(tmp_path) -> None:
    options = await _options(tmp_path, None)
    assert options.env["CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS"] == "1"
    assert options.env["CLAUDE_CODE_FORK_SUBAGENT"] == "0"


async def test_a_tool_result_with_pictures_fits_through_the_sdk(tmp_path) -> None:
    options = await _options(tmp_path, None)
    assert options.max_buffer_size == 32 * 1024 * 1024


async def test_a_chosen_agent_runs_the_turn_itself_without_subagents(tmp_path) -> None:
    options = await _options(tmp_path, "messenger")
    assert options.agents == {}
    assert str(options.system_prompt).startswith("You send messages.")
    assert options.model == "sonnet"  # the agent's own model
    assert options.skills == ["message-style"]


async def test_the_cli_gets_only_the_credential_agent_auth_names(tmp_path) -> None:
    (tmp_path / "s").mkdir()
    (tmp_path / "a").mkdir()
    subscription = (await _options(tmp_path / "s", None)).env
    assert subscription["CLAUDE_CODE_OAUTH_TOKEN"] == "oauth"
    assert subscription["ANTHROPIC_API_KEY"] == ""
    api_key = (await _options(tmp_path / "a", None, "api_key")).env
    assert api_key["ANTHROPIC_API_KEY"] == "key"
    assert api_key["CLAUDE_CODE_OAUTH_TOKEN"] == ""


async def test_in_the_sandbox_on_a_runner_the_orchestrator_still_hands_work_on(tmp_path) -> None:
    relay = ConnectorRelay(ConnectorClientOpener())
    options = await _options(tmp_path, None, host=_Host(), relay=relay, helper=True)
    assert "helper" in options.agents  # type: ignore[operator]
    assert "drive" in options.mcp_servers  # type: ignore[operator]  # the helper's, relayed
    assert options.mcp_servers["drive"]["type"] == "sdk"  # type: ignore[index]

    (tmp_path / "w").mkdir()
    wider = await _options(
        tmp_path / "w", None, host=_Host(HostAccess.FILES), relay=relay, helper=True
    )
    assert wider.agents == {}  # they would share the turn's wider scope
    assert "drive" not in wider.mcp_servers  # type: ignore[operator]


async def test_a_turn_answering_a_person_takes_their_messages_after_each_tool(tmp_path) -> None:
    options = await _options(tmp_path, None, steering=SteeringInbox(), steerable=True)
    assert set(options.hooks or {}) == {"SubagentStart", "PostToolUse", "PostToolUseFailure"}


async def test_a_turn_without_a_person_takes_no_messages(tmp_path) -> None:
    options = await _options(tmp_path, None, steering=SteeringInbox(), steerable=False)
    assert set(options.hooks or {}) == {"SubagentStart"}


async def test_messages_for_a_turn_on_a_runner_go_through_its_hooks(tmp_path) -> None:
    inbox = SteeringInbox()
    inbox.open("c", "u")
    inbox.offer(
        Steer(id="1", conversation_id="c", user_id="u", sender_name="P", text="x", notice="n")
    )
    options = await _options(
        tmp_path, "local", host=_Host(), steering=inbox, steerable=True, own_history=False
    )
    after = (options.hooks or {})["PostToolUse"][0].hooks[0]
    out = await after({"hook_event_name": "PostToolUse"}, None, {"signal": None})
    assert "x" in out["hookSpecificOutput"]["additionalContext"]
    # Handed work: what it took is told to the turn that handed it on.
    assert [agent for agent, _ in inbox.handed_on("c")] == ["local"]
