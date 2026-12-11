import pytest

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.thread_starter import ThreadStarter
from aios.conversations.background_agent_starter import BackgroundAgentStarter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.agents.agent import Agent
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.user import User
from aios.tools.run_agent_approval_rule import RunAgentApprovalRule
from aios.tools.run_agent_tool import RunAgentTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.users.permission_audience import PermissionAudience
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.world import World

TOOL = RunAgentApprovalRule.TOOL


class _StartingChannel(FakeChannel, ThreadStarter):
    runs = 0

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        _StartingChannel.runs += 1
        return ChannelBinding(channel=self.name, address=address, thread=f"run-{self.runs}")


async def _world() -> World:
    world = await World().setup()
    for agent in (
        Agent(id="orchestrator", description="Main.", prompt="p", available_to=["everyone"]),
        Agent(id="ai-os-configurator", description="Config.", prompt="p"),
        Agent(id="calendar", description="Calendars.", prompt="p", available_to=["everyone"]),
        Agent(id="secret", description="Admins only.", prompt="p"),
        Agent(id="off", description="Off.", prompt="p", enabled=False),
    ):
        await world.agents.put(agent)
    return world


def _catalog(world: World) -> AgentCatalog:
    return AgentCatalog(world.agents, PermissionAudience(world.authorizer))


def _rule(world: World) -> RunAgentApprovalRule:
    return RunAgentApprovalRule(_catalog(world), world.conversations, world.permissions)


def _call(
    user: User, agent: str, prompt: str = "plan my week", conversation: str = "c1"
) -> ToolCall:
    return ToolCall(
        tool_name=TOOL,
        tool_input={"agent": agent, "prompt": prompt},
        user=user,
        conversation_id=conversation,
        agent="general",
    )


async def test_the_rule_asks_before_starting_an_agent() -> None:
    world = await _world()
    asked = _rule(world).evaluate(_call(world.alice, "calendar"))
    assert asked is not None and asked.verdict is PolicyVerdict.ASK
    assert "calendar" in asked.question and "plan my week" in asked.question


async def test_the_rule_refuses_what_cannot_be_started() -> None:
    world = await _world()
    rule = _rule(world)
    for call in (
        _call(world.alice, "orchestrator"),
        _call(world.alice, "ai-os-configurator"),
        _call(world.alice, "off"),
        _call(world.alice, "nobody"),
        _call(world.bob, "secret"),  # administrators only
        _call(world.alice, "calendar", prompt="  "),
    ):
        assert rule.evaluate(call).verdict is PolicyVerdict.DENY, call  # type: ignore[union-attr]
    other = _call(world.alice, "calendar").model_copy(update={"tool_name": "mcp__aios__x"})
    assert rule.evaluate(other) is None


async def test_a_started_conversation_may_not_start_another_agent() -> None:
    world = await _world()
    binding = ChannelBinding(channel="fake", address="alice", thread="t")
    started = await world.resolver.resolve(binding, world.alice, "calendar")
    await world.resolver.update(started.id, started_from="c0")
    decision = _rule(world).evaluate(_call(world.alice, "calendar", conversation=started.id))
    assert decision is not None and decision.verdict is PolicyVerdict.DENY


async def test_permissions_allow_or_deny_the_question_away() -> None:
    world = await _world()
    await world.agents.put(
        Agent(id="general", description="g", prompt="p", permissions={TOOL: "allow"})
    )
    assert _rule(world).evaluate(_call(world.alice, "calendar")).verdict is PolicyVerdict.ALLOW  # type: ignore[union-attr]
    world.permission_values[TOOL] = ToolApproval.DENY  # a global deny is final
    assert _rule(world).evaluate(_call(world.alice, "calendar")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]


def _wire(world: World) -> tuple[RunAgentTool, BackgroundAgentStarter, _StartingChannel]:
    fake = _StartingChannel("fake")
    world.channels = ChannelDirectory({"fake": lambda: fake}, ["fake"])
    world.gateway._channels = world.channels
    world.gateway._delivery = ConversationDelivery(world.channels)
    starter = BackgroundAgentStarter(
        ThreadOpener(world.channels), world.gateway, world.conversations
    )
    return RunAgentTool(_catalog(world), starter), starter, fake


def _context(world: World, user: User) -> ToolContext:
    return ToolContext(
        conversation_id="c1",
        user=user,
        binding=ChannelBinding(channel="fake", address=user.id, thread="t"),
    )


async def test_the_tool_starts_the_agent_in_a_conversation_of_its_own() -> None:
    world = await _world()
    tool, starter, fake = _wire(world)

    answer = await tool.run(
        {"agent": "calendar", "prompt": "plan my week"}, _context(world, world.alice)
    )
    await starter.wait_idle()

    assert "calendar" in answer
    [request] = world.engine.requests  # type: ignore[attr-defined]
    assert request.user.id == "alice" and request.conversation.agent == "calendar"
    assert "plan my week" in request.text and "orchestrator" in request.text
    conversation = world.resolver.find(request.binding)
    assert conversation is not None and conversation.started_from == "c1"


async def test_the_tool_lists_only_startable_agents() -> None:
    world = await _world()
    tool, _, _ = _wire(world)
    assert tool.input_schema_for(_context(world, world.alice))["properties"]["agent"]["enum"] == [
        "calendar",
        "secret",
    ]
    assert tool.input_schema_for(_context(world, world.bob))["properties"]["agent"]["enum"] == [
        "calendar"
    ]
    with pytest.raises(ToolError):
        await tool.run({"agent": "secret", "prompt": "x"}, _context(world, world.bob))


async def test_the_tool_fails_when_the_user_cannot_be_reached() -> None:
    world = await _world()
    tool, _, _ = _wire(world)
    nobody = User(id="carol", name="Carol", group_ids=world.alice.group_ids)
    with pytest.raises(ToolError, match="cannot be reached"):
        await tool.run({"agent": "calendar", "prompt": "x"}, _context(world, nobody))
