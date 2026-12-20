import asyncio
from typing import Any

from claude_agent_sdk import PermissionResultAllow, ToolPermissionContext

from aios.agents.agent_tracker import AgentTracker
from aios.approvals.allow_request import AllowRequest
from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_permits import ToolPermits
from aios.workflows.workflow_tool_caller import WorkflowToolCaller
from tests.fakes.world import World

ALICE = ChannelAccount(channel="fake", address="alice")
BINDING = ChannelBinding(channel="fake", address="alice", thread="run")


def _policy(w: World) -> RuleBasedApprovalPolicy:
    return RuleBasedApprovalPolicy(
        [LiftableRule(ToolApprovalRule(w.permissions), w.allow_rules, w.allow_rule_uses)]
    )


async def _answer_with(w: World, allow: AllowRequest) -> None:
    for _ in range(50):
        await asyncio.sleep(0)
        pending = [a for a in w.approvals.all() if a.answer is None]
        if pending:
            assert await w.approval_service.answer(pending[0].id, "Yes", ALICE, allow=allow)
            return
    raise AssertionError("nothing was asked")


async def test_a_trigger_runs_turn_is_asked_once_then_allowed_from_now_on() -> None:
    """A trigger's run is a turn like any other, through the tool gate: the question
    carries its call, and a Yes with "allow from now on" spares the next one."""
    w = await World().setup()
    w.permission_values["mcp__mail__send"] = ToolApproval.ASK
    gate = ToolPermissionGate(_policy(w), w.approval_service)
    context = ToolContext(conversation_id="run", user=w.alice, binding=BINDING)
    check = gate.for_context(context, AgentTracker(), ToolPermits())
    first = asyncio.create_task(check("mcp__mail__send", {"to": "ann"}, ToolPermissionContext()))
    await _answer_with(w, AllowRequest(scope=AllowScope.EXACT))
    assert isinstance(await first, PermissionResultAllow)
    [approval] = w.approvals.all()
    assert approval.call is not None and approval.call.agent == "orchestrator"
    again = await check("mcp__mail__send", {"to": "ann"}, ToolPermissionContext())
    assert isinstance(again, PermissionResultAllow)
    assert len(w.approvals.all()) == 1
    other = asyncio.create_task(check("mcp__mail__send", {"to": "bob"}, ToolPermissionContext()))
    await asyncio.sleep(0.01)
    assert len(w.approvals.all()) == 2
    other.cancel()


class _Note(AiosTool):
    @property
    def name(self) -> str:
        return "note"

    @property
    def description(self) -> str:
        return "Notes."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        return "noted"


class _Conversation:
    async def open(self, session: object) -> tuple[str, ChannelBinding]:
        return "run", BINDING

    async def reach(self, session: object) -> tuple[str, ChannelBinding]:
        return "run", BINDING


class _Run:
    workflow = "daily"


class _Session:
    def __init__(self, w: World) -> None:
        self.user = w.alice
        self.run = _Run()

    async def waiting(self, key: str) -> None:
        return None

    async def resumed(self, key: str) -> None:
        return None


async def test_a_workflow_step_is_asked_once_then_allowed_from_now_on() -> None:
    w = await World().setup()
    w.permission_values["mcp__aios__note"] = ToolApproval.ASK
    caller = WorkflowToolCaller(_policy(w), w.approval_service, _Conversation())  # type: ignore[arg-type]
    session = _Session(w)
    first = asyncio.create_task(caller.call(_Note(), {"x": 1}, session, "k"))  # type: ignore[arg-type]
    await _answer_with(w, AllowRequest(scope=AllowScope.TOOL))
    assert await first == "noted"
    [rule] = w.allow_rule_store.all()
    assert rule.agent is None  # a step's call is a direct call
    assert await caller.call(_Note(), {"x": 2}, session, "k") == "noted"  # type: ignore[arg-type]
    assert len(w.approvals.all()) == 1
