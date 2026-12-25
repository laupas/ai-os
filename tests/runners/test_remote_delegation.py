from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User
from aios.runners.runner_delegation import RunnerDelegation
from aios.tools.run_remote_agent_tool import RunRemoteAgentTool
from aios.tools.tool_context import ToolContext
from aios.web.agent_edit_scope import AgentEditScope
from tests.agents.agent_world import AgentWorld

USER = User(id="u", name="Alice")
REMOTE = "mcp__aios__run_remote_agent"


def _call(caller: str, tool: str, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=tool, tool_input=tool_input, user=USER, conversation_id="c", agent=caller
    )


def _denied(w: AgentWorld, call: ToolCall) -> bool:
    decision = w.rule.evaluate(call)
    return decision is not None and decision.verdict is PolicyVerdict.DENY


async def _world(tmp_path) -> AgentWorld:  # type: ignore[no-untyped-def]
    w = AgentWorld(tmp_path)
    await w.agents.save(Agent(id="local", description="On the Mac.", prompt="p", runs_on=["mac"]))
    return w


async def test_an_agent_that_delegates_hands_work_to_agents_on_runners(tmp_path) -> None:
    w = await _world(tmp_path)
    assert not _denied(w, _call("orchestrator", REMOTE, agent="local", task="x"))
    assert _denied(w, _call("orchestrator", REMOTE, agent="calendar", task="x"))
    assert _denied(w, _call("messenger", REMOTE, agent="local", task="x"))


async def test_an_agent_on_a_runner_is_no_subagent(tmp_path) -> None:
    w = await _world(tmp_path)
    assert _denied(w, _call("orchestrator", "Task", subagent_type="local"))
    listing = w.agents.prompt_of(Agent(id="o", description="d", prompt="Agents:\n{{agents}}"), USER)
    assert "`local`: On the Mac. (runs on a runner" in listing


async def test_only_an_administrator_decides_where_an_agent_runs(tmp_path) -> None:
    w = await _world(tmp_path)
    scope = AgentEditScope(w.agents, w.connectors, w.store, _NoAudience())  # type: ignore[arg-type]
    caller = _Caller()
    before = w.agents.get("calendar")
    assert before is not None
    moved = before.model_copy(update={"runs_on": ["mac"]})
    assert (
        scope.refusal(caller, before, moved) == "only an administrator decides where an agent runs"
    )  # type: ignore[arg-type]
    current = w.agents.get("local")
    assert current is not None
    opened = current.model_copy(update={"host_access": "full"})
    assert scope.refusal(caller, current, opened) is not None  # type: ignore[arg-type]


class _NoAudience:
    def includes(self, user: object, available_to: object) -> bool:
        return False


class _Caller:
    user = User(id="m", name="Manager")

    def can(self, permission: object) -> bool:
        return False


class _EveryoneOnly:
    def includes(self, user: object, available_to: list[str] | None) -> bool:
        return "everyone" in (available_to or [])


async def test_run_remote_agent_names_only_the_agents_available_to_the_user(tmp_path) -> None:
    w = AgentWorld(tmp_path, _EveryoneOnly())  # type: ignore[arg-type]
    await w.agents.save(
        Agent(
            id="open", description="Shared.", prompt="p", runs_on=["mac"], available_to=["everyone"]
        )
    )
    await w.agents.save(
        Agent(id="closed", description="Secret.", prompt="p", runs_on=["mac"], available_to=[])
    )
    delegation = RunnerDelegation(w.agents, None, None, None, _EveryoneOnly())  # type: ignore[arg-type]
    tool = RunRemoteAgentTool(delegation)
    binding = ChannelBinding(channel="web", address="a", thread="t")
    context = ToolContext(conversation_id="c", user=USER, binding=binding)
    assert tool.input_schema_for(context)["properties"]["agent"]["enum"] == ["open"]
    described = tool.description_for(context)
    assert "open: Shared." in described and "closed" not in described and "Secret" not in described
    assert "closed" not in tool.description and "closed" not in str(tool.input_schema)


async def test_a_delegated_run_reports_progress_and_holds_the_outer_clock(tmp_path) -> None:
    from datetime import UTC, datetime

    from aios.engine.agent_engine import AgentEngine
    from aios.engine.turn_deadline import TurnDeadline
    from aios.engine.turn_result import TurnResult
    from aios.entities.conversations.conversation import Conversation
    from aios.entities.runners.remote_session import RemoteSession
    from aios.progress.progress_event import ProgressEvent
    from aios.storage.collection import Collection
    from aios.storage.collection_definition import CollectionDefinition
    from aios.storage.in_memory_document_store import InMemoryDocumentStore

    w = AgentWorld(tmp_path, _EveryoneOnly())  # type: ignore[arg-type]
    await w.agents.save(
        Agent(id="mac", description="d", prompt="p", runs_on=["mac"], available_to=["everyone"])
    )
    deadline = TurnDeadline(60)
    paused: list[bool] = []
    steerable: list[bool] = []

    class _Engine(AgentEngine):
        async def run_turn(self, request, on_progress, on_text=None):  # type: ignore[no-untyped-def]
            paused.append(deadline._waiting > 0)
            steerable.append(request.steerable)
            await on_progress(ProgressEvent(label="Reading notes.md", tool_name="Read"))
            return TurnResult(text="done", session_id="s1")

    conversations: Collection[Conversation] = Collection(
        CollectionDefinition(name="conversations", entity=Conversation), InMemoryDocumentStore()
    )
    at = datetime(2026, 12, 11, tzinfo=UTC)
    await conversations.put(Conversation(id="c", created_at=at, updated_at=at))
    sessions: Collection[RemoteSession] = Collection(
        CollectionDefinition(name="remote-sessions", entity=RemoteSession),
        InMemoryDocumentStore(),
    )
    delegation = RunnerDelegation(w.agents, _Engine(), conversations, sessions, _EveryoneOnly())  # type: ignore[arg-type]
    seen: list[str] = []

    async def progress(event: ProgressEvent) -> None:
        seen.append(event.label)

    binding = ChannelBinding(channel="web", address="a", thread="t")
    context = ToolContext(
        conversation_id="c",
        user=USER,
        binding=binding,
        deadline=deadline,
        progress=progress,
        steerable=True,
    )
    async with deadline.running():
        answer = await delegation.run("mac", "look", context)
    assert answer == "done"
    assert seen == ["mac: Reading notes.md"]
    assert paused == [True]
    assert steerable == [True]  # a message sent meanwhile reaches the agent at work


async def test_a_manager_adds_only_the_built_in_tools_left_to_them(tmp_path) -> None:
    w = await _world(tmp_path)
    scope = AgentEditScope(
        w.agents,
        w.connectors,
        w.store,  # type: ignore[arg-type]
        _NoAudience(),  # type: ignore[arg-type]
        manager_tools=lambda: ["WebFetch", "Bash"],
    )
    caller = _Caller()
    before = w.agents.get("calendar")
    assert before is not None
    assert scope.manager_tools() == {"WebFetch"}  # never Bash, whatever aios.yaml says
    fetch = before.model_copy(update={"builtin_tools": [*before.builtin_tools, "WebFetch"]})
    assert scope.refusal(caller, before, fetch) is None  # type: ignore[arg-type]
    write = before.model_copy(update={"builtin_tools": [*before.builtin_tools, "Write"]})
    assert scope.refusal(caller, before, write) == (  # type: ignore[arg-type]
        "only an administrator grants built-in tools: Write"
    )
    asked = Agent.model_validate({**fetch.model_dump(), "permissions": {"WebFetch": "ask"}})
    assert scope.refusal(caller, before, asked) is None  # type: ignore[arg-type]
    loosened = Agent.model_validate({**fetch.model_dump(), "permissions": {"WebFetch": "allow"}})
    assert "only an administrator loosens" in (scope.refusal(caller, before, loosened) or "")  # type: ignore[arg-type]
