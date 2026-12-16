from typing import Any

from claude_agent_sdk import (
    ClaudeAgentOptions,
    PermissionResultAllow,
    PermissionResultDeny,
    ToolPermissionContext,
)

from aios.agents.agent_tracker import AgentTracker
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.host_scope import HostScope
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_call import ToolCall
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.runners.host_access import HostAccess
from aios.entities.users.user import User
from aios.runners.cli_command import CliCommand
from aios.tools.aios_tool import AiosTool
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.tool_context import ToolContext
from aios.tools.tool_permits import ToolPermits

NAME = "mcp__aios__note"


class NoteTool(AiosTool):
    def __init__(self) -> None:
        self.runs: list[dict[str, Any]] = []

    @property
    def name(self) -> str:
        return "note"

    @property
    def description(self) -> str:
        return "Notes something."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": {"text": {"type": "string"}}}

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        self.runs.append(args)
        return "noted"


class DenyNotes(ApprovalRule):
    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        return PolicyDecision.deny("no") if call.tool_input.get("text") == "secret" else None


def _context(on_runner: bool) -> ToolContext:
    scope = HostScope(runner="mac", access=HostAccess.SANDBOX, workdir="/tmp/w")
    host = scope if on_runner else None
    return ToolContext(
        conversation_id="c",
        user=User(id="u", name="U"),
        binding=ChannelBinding(channel="web", address="a", thread="t"),
        host=host,
    )


def _handler(tool: NoteTool, context: ToolContext, permits: ToolPermits):
    return AiosToolServer._wrap(tool, context, permits).handler


async def test_a_runner_cannot_run_a_tool_it_was_not_allowed() -> None:
    tool, permits = NoteTool(), ToolPermits()
    result = await _handler(tool, _context(on_runner=True), permits)({"text": "hi"})
    assert result.get("is_error") and not tool.runs


async def test_an_allowed_call_runs_once_and_only_as_allowed() -> None:
    tool, permits, context = NoteTool(), ToolPermits(), _context(on_runner=True)
    permits.expect(AiosToolServer.TOOL_PREFIX)  # as the tool server does when built
    gate = ToolPermissionGate(RuleBasedApprovalPolicy([DenyNotes()]), approvals=None)  # type: ignore[arg-type]
    check = gate.for_context(context, AgentTracker(), permits)
    allowed = await check(NAME, {"text": "hi"}, ToolPermissionContext())
    assert isinstance(allowed, PermissionResultAllow)
    denied = await check(NAME, {"text": "secret"}, ToolPermissionContext())
    assert isinstance(denied, PermissionResultDeny)
    handler = _handler(tool, context, permits)
    assert (await handler({"text": "other"})).get("is_error")
    assert (await handler({"text": "secret"})).get("is_error")
    assert not (await handler({"text": "hi"})).get("is_error")
    assert (await handler({"text": "hi"})).get("is_error")
    assert tool.runs == [{"text": "hi"}]


async def test_in_ai_os_itself_a_call_without_a_permit_still_runs() -> None:
    tool = NoteTool()
    result = await _handler(tool, _context(on_runner=False), ToolPermits())({"text": "hi"})
    assert not result.get("is_error") and tool.runs == [{"text": "hi"}]


async def test_an_allowed_connector_call_gets_a_permit_for_its_relay() -> None:
    permits = ToolPermits()
    permits.expect("mcp__gcal__")  # as the relay does
    gate = ToolPermissionGate(RuleBasedApprovalPolicy([]), approvals=None)  # type: ignore[arg-type]
    check = gate.for_context(_context(on_runner=True), AgentTracker(), permits)
    await check("mcp__gcal__list_events", {"day": "today"}, ToolPermissionContext())
    await check("mcp__drive__search", {"q": "x"}, ToolPermissionContext())
    assert permits.take("mcp__gcal__list_events", {"day": "today"})
    assert not permits._open  # nothing kept for a server that takes no permits


def test_the_cli_on_a_runner_asks_ai_os_before_each_tool() -> None:
    async def can_use_tool(*_: object) -> PermissionResultAllow:
        return PermissionResultAllow()

    args = CliCommand.args(ClaudeAgentOptions(can_use_tool=can_use_tool))
    # The SDK writes it as one argument since 0.2.191 (`--flag=value`), as two before.
    pairs = zip(args, [*args[1:], ""], strict=True)
    assert "--permission-prompt-tool=stdio" in args or (
        ("--permission-prompt-tool", "stdio") in pairs
    )


class AgentNoteTool(NoteTool):
    def __init__(self) -> None:
        super().__init__()
        self.agents: list[str | None] = []

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        self.agents.append(context.agent)
        return await super().run(args, context)


async def test_a_tool_learns_the_calling_agent_from_its_permit_not_its_input() -> None:
    tool, permits, context = AgentNoteTool(), ToolPermits(), _context(on_runner=False)
    permits.expect(AiosToolServer.TOOL_PREFIX)
    gate = ToolPermissionGate(RuleBasedApprovalPolicy([]), approvals=None)  # type: ignore[arg-type]
    check = gate.for_context(context, AgentTracker("general"), permits)
    await check(NAME, {"text": "hi", "agent": "orchestrator"}, ToolPermissionContext())
    handler = _handler(tool, context, permits)
    await handler({"text": "hi", "agent": "orchestrator"})
    # Without a permit (in ai-os itself it still runs, logged): no agent is named.
    await handler({"text": "hi", "agent": "orchestrator"})
    assert tool.agents == ["general", None]
    assert context.agent is None  # the turn's context is not changed


def test_equal_calls_take_their_permits_in_order() -> None:
    permits = ToolPermits()
    permits.expect("mcp__aios__")
    permits.grant(NAME, {"text": "x"}, "general")
    permits.grant(NAME, {"text": "x"}, "writer")
    first, second = (
        permits.take_permit(NAME, {"text": "x"}),
        permits.take_permit(NAME, {"text": "x"}),
    )
    assert first is not None and second is not None
    assert (first.agent, second.agent) == ("general", "writer")
    assert permits.take_permit(NAME, {"text": "x"}) is None
