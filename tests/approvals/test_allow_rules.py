from datetime import timedelta
from typing import Any

from aios.approvals.allow_request import AllowRequest
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.argument_digest import ArgumentDigest
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from aios.tools.data_access_approval_rule import DataAccessApprovalRule
from tests.fakes.approval_world import ApprovalWorld

TOOL = "mcp__mail__send"
CAROL = ChannelAccount(channel="fake", address="carol")
BOB = ChannelAccount(channel="fake", address="bob")


def _call(a: ApprovalWorld, tool_input: dict[str, Any], agent: str | None = "helper") -> ToolCall:
    return ToolCall(
        tool_name=TOOL, tool_input=tool_input, user=a.w.bob, conversation_id="c1", agent=agent
    )


async def _world() -> ApprovalWorld:
    a = await ApprovalWorld().setup()
    a.w.permission_values[TOOL] = ToolApproval.ASK
    await a.conversation("c1", "bob")
    return a


async def _allowed(a: ApprovalWorld, scope: AllowScope, **kwargs: Any) -> AllowRule:
    """Asks about a call like a turn does; Carol answers Yes, allowing from now on."""
    decision = a.policy().evaluate(_call(a, {"to": "ann@example.com", "body": "Hi"}))
    assert decision.verdict is PolicyVerdict.ASK and decision.call is not None
    task, approval = await a.ask(call=decision.call)
    assert await a.service.answer(
        approval.id, "Yes", CAROL, allow=AllowRequest(scope=scope, **kwargs)
    )
    assert await task == "Yes"
    [rule] = a.rule_store.all()
    stored = a.w.approvals.get(approval.id)
    assert stored is not None and stored.rule_id == rule.id
    return rule


def _verdict(a: ApprovalWorld, tool_input: dict[str, Any], agent: str | None = "helper") -> str:
    return a.policy().evaluate(_call(a, tool_input, agent)).verdict.value


async def test_the_tool_for_its_agent_skips_the_next_questions() -> None:
    a = await _world()
    rule = await _allowed(a, AllowScope.TOOL)
    assert (rule.author_id, rule.agent, rule.arguments) == ("carol", "helper", {})
    assert rule.expires_at == rule.created_at + timedelta(days=30)
    assert _verdict(a, {"to": "someone@else.com", "body": "Other"}) == "allow"
    assert _verdict(a, {"to": "ann@example.com"}, agent="other") == "ask"
    assert _verdict(a, {"to": "ann@example.com"}, agent=None) == "ask"


async def test_the_exact_call_skips_only_the_same_arguments() -> None:
    a = await _world()
    await _allowed(a, AllowScope.EXACT)
    assert _verdict(a, {"to": "ann@example.com", "body": "Hi"}) == "allow"
    assert _verdict(a, {"to": "ann@example.com", "body": "Bye"}) == "ask"


async def test_a_pattern_skips_calls_with_the_same_recipient() -> None:
    a = await _world()
    rule = await _allowed(a, AllowScope.PATTERN)
    assert rule.arguments == {"to": ArgumentDigest.of("ann@example.com")}
    assert _verdict(a, {"to": "ann@example.com", "body": "Anything"}) == "allow"
    assert _verdict(a, {"to": "eve@example.com", "body": "Hi"}) == "ask"


async def test_a_pattern_may_name_the_arguments_in_the_console() -> None:
    a = await _world()
    rule = await _allowed(a, AllowScope.PATTERN, keys=["body"], days=0)
    assert rule.arguments == {"body": ArgumentDigest.of("Hi")} and rule.expires_at is None
    assert _verdict(a, {"to": "eve@example.com", "body": "Hi"}) == "allow"


async def test_a_rule_lapses_when_it_expires() -> None:
    a = await _world()
    await _allowed(a, AllowScope.TOOL, days=1)
    a.w.clock.advance(timedelta(days=1, seconds=1))
    assert _verdict(a, {"to": "x"}) == "ask"


async def test_a_rule_stops_when_its_author_loses_the_right_and_returns_with_it() -> None:
    a = await _world()
    await _allowed(a, AllowScope.TOOL)
    group = a.w.groups.get("approvers")
    assert group is not None
    await a.w.groups.put(group.model_copy(update={"permissions": set()}))
    assert _verdict(a, {"to": "x"}) == "ask"
    rule = a.rule_store.all()[0]
    assert a.allow_rules.why_not(rule) == "Carol may no longer approve this"
    await a.w.groups.put(group)
    assert _verdict(a, {"to": "x"}) == "allow"


async def test_a_rule_stops_when_its_author_leaves_the_group() -> None:
    a = await _world()
    await _allowed(a, AllowScope.TOOL)
    await a.w.users.put(a.carol.model_copy(update={"group_ids": []}))
    assert _verdict(a, {"to": "x"}) == "ask"


async def test_a_rule_stops_when_its_author_is_removed() -> None:
    a = await _world()
    await _allowed(a, AllowScope.TOOL)
    await a.w.users.delete("carol")
    assert _verdict(a, {"to": "x"}) == "ask"
    assert a.allow_rules.why_not(a.rule_store.all()[0]) == "its author is no longer a user"


class _AdminQuestion(ApprovalRule):
    """A liftable question only an administrator answers."""

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        return PolicyDecision.ask("Admin only?", Permission.ADMINISTER)


def _rule(author: str, **update: Any) -> AllowRule:
    from datetime import UTC, datetime

    fields: dict[str, Any] = {
        "id": f"r-{author}",
        "scope": AllowScope.TOOL,
        "tool_name": TOOL,
        "agent": "helper",
        "author_id": author,
        "owner_id": "bob",
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return AllowRule(**(fields | update))


async def test_a_rule_never_reaches_beyond_what_its_author_could_approve() -> None:
    a = await _world()
    policy = RuleBasedApprovalPolicy([LiftableRule(_AdminQuestion(), a.allow_rules, a.uses)])
    await a.rule_store.put(_rule("carol"))
    assert policy.evaluate(_call(a, {})).verdict is PolicyVerdict.ASK
    await a.rule_store.put(_rule("alice"))
    assert policy.evaluate(_call(a, {})).verdict is PolicyVerdict.ALLOW


async def test_a_rule_never_skips_a_question_ai_os_keeps() -> None:
    """Even an administrator's rule for the tool leaves a data write set to `ask`
    asked: the kept rule's question comes first and is never wrapped."""
    a = await _world()
    data_put = "mcp__aios__data_put"
    a.w.permission_values["data:users"] = DataAccess.ASK
    a.w.configurable.apply(a.w.users.definition)
    await a.rule_store.put(_rule("alice", tool_name=data_put))
    policy = a.policy(DataAccessApprovalRule(a.w.registry, a.w.permissions))
    call = ToolCall(
        tool_name=data_put,
        tool_input={"collection": "users", "id": "bob", "document": {"name": "B"}},
        user=a.w.alice,
        conversation_id="c1",
        agent="helper",
    )
    decision = policy.evaluate(call)
    assert decision.verdict is PolicyVerdict.ASK
    assert decision.call is None  # so "allow from now on" is not offered either


async def test_no_rule_applies_in_an_anonymous_visitors_chat() -> None:
    a = await _world()
    await a.rule_store.put(_rule("alice"))
    conversation = await a.conversation("v1", "bob")
    await a.w.conversations.put(
        conversation.model_copy(
            update={"context": ConversationContext(source="faq", visitor="abc")}
        )
    )
    call = _call(a, {}).model_copy(update={"conversation_id": "v1"})
    assert a.policy().evaluate(call).verdict is PolicyVerdict.ASK


async def test_each_skipped_question_is_audited() -> None:
    a = await _world()
    rule = await _allowed(a, AllowScope.TOOL)
    assert _verdict(a, {"to": "x"}) == "allow"
    entries = await a.audit()
    assert any(e.startswith(f"approval-rules|{rule.id}|ai-os|skipped") for e in entries)
    assert any(e.startswith(f"approval-rules|{rule.id}|Carol|approval-rules/") for e in entries)


async def test_the_rule_is_one_commit_and_the_answer_one_audit_entry_by_the_approver() -> None:
    a = await _world()
    rule = await _allowed(a, AllowScope.PATTERN)
    assert a.commits == [
        f"Carol: approval-rules/{rule.id}: "
        "Carol allows mail send for helper (of Bob) with the same to"
    ]
    entries = await a.audit()
    answered = [e for e in entries if e.startswith("approvals|")]
    assert len(answered) == 1
    assert answered[0].split("|")[2] == "Carol"
    assert f"allowed from now on (rule {rule.id})" in answered[0]


async def test_no_rule_is_made_from_a_no_or_by_someone_who_may_not_answer() -> None:
    a = await _world()
    decision = a.policy().evaluate(_call(a, {"to": "ann@example.com"}))
    task, approval = await a.ask(call=decision.call)
    tool = AllowRequest(scope=AllowScope.TOOL)
    assert a.service.allow_refusal(approval, a.w.bob, tool) == "You may not approve this."
    assert not await a.service.answer(approval.id, "Yes", BOB, allow=tool)
    assert await a.service.answer(approval.id, "No", CAROL, allow=tool)
    assert await task == "No"
    assert a.rule_store.all() == []


async def test_only_what_the_approval_offers_may_be_allowed() -> None:
    a = await _world()
    decision = a.policy().evaluate(_call(a, {"body": "no recipient"}))
    _, approval = await a.ask(call=decision.call)
    carol = a.w.users.get("carol")
    pattern = AllowRequest(scope=AllowScope.PATTERN)
    # Nothing to keep by default: the console names the arguments.
    assert a.service.allow_refusal(approval, carol, pattern) == "Choose arguments the call has."
    named = AllowRequest(scope=AllowScope.PATTERN, keys=["body"])
    assert a.service.allow_refusal(approval, carol, named) is None
    empty = await a.ask(call=decision.call.model_copy(update={"tool_input": {}}))
    assert "cannot be allowed" in (a.service.allow_refusal(empty[1], carol, pattern) or "")
    outside = AllowRequest(scope=AllowScope.PATTERN, keys=["to"])
    decision = a.policy().evaluate(_call(a, {"to": "x", "body": "y"}))
    _, other = await a.ask(call=decision.call)
    assert a.service.allow_refusal(other, carol, outside) is None
    wrong = AllowRequest(scope=AllowScope.PATTERN, keys=["cc"])
    assert a.service.allow_refusal(other, carol, wrong) == "Choose arguments the call has."


async def test_a_question_without_its_call_offers_nothing() -> None:
    a = await _world()
    _, approval = await a.ask()
    carol = a.w.users.get("carol")
    refusal = a.service.allow_refusal(approval, carol, AllowRequest(scope=AllowScope.EXACT))
    assert refusal == "This question cannot be allowed from now on."


ALICE = ChannelAccount(channel="fake", address="alice")


def _call_for(a: ApprovalWorld, user_id: str) -> ToolCall:
    user = a.w.users.get(user_id)
    assert user is not None
    return ToolCall(
        tool_name=TOOL, tool_input={"to": "x"}, user=user, conversation_id="c1", agent="helper"
    )


async def _answered(a: ApprovalWorld, who: ChannelAccount, **allow: Any) -> AllowRule | str:
    decision = a.policy().evaluate(_call(a, {"to": "ann@example.com"}))
    assert decision.call is not None
    task, approval = await a.ask(call=decision.call)
    request = AllowRequest(scope=AllowScope.TOOL, **allow)
    user = a.w.users.get(who.address)
    refused = a.service.allow_refusal(approval, user, request)
    if refused is not None:
        task.cancel()
        return refused
    assert await a.service.answer(approval.id, "Yes", who, allow=request)
    await task
    return a.rule_store.all()[-1]


async def test_a_rule_for_the_person_covers_only_their_calls() -> None:
    a = await _world()
    rule = await _answered(a, CAROL)
    assert isinstance(rule, AllowRule) and rule.reach.value == "person" and rule.owner_id == "bob"
    assert a.policy().evaluate(_call_for(a, "bob")).verdict is PolicyVerdict.ALLOW
    assert a.policy().evaluate(_call_for(a, "alice")).verdict is PolicyVerdict.ASK


async def test_a_team_rule_covers_the_team_and_only_from_a_team_approver_in_it() -> None:
    a = await _world()
    dave = a.carol.model_copy(
        update={"id": "dave", "name": "Dave", "group_ids": [], "accounts": []}
    )
    await a.w.users.put(dave)
    refused = await _answered(a, CAROL, reach="team", team_id="other")
    assert refused == "You may allow this only for a team of yours, with approve_team."
    rule = await _answered(a, CAROL, reach="team", team_id="t1")
    assert isinstance(rule, AllowRule) and rule.team_id == "t1"
    assert a.policy().evaluate(_call_for(a, "dave")).verdict is PolicyVerdict.ALLOW
    assert a.policy().evaluate(_call_for(a, "alice")).verdict is PolicyVerdict.ASK
    await a.w.users.put(dave.model_copy(update={"team_ids": []}))
    assert a.policy().evaluate(_call_for(a, "dave")).verdict is PolicyVerdict.ASK


async def test_a_rule_for_everyone_is_an_administrators_and_outlives_their_activation() -> None:
    a = await _world()
    refused = await _answered(a, CAROL, reach="everyone")
    assert refused == "Only an administrator allows this for everyone."
    rule = await _answered(a, ALICE, reach="everyone")
    assert isinstance(rule, AllowRule) and rule.reach.value == "everyone"
    a.w.activations.enforced = True  # Alice's activation is over: the rule stays
    assert a.policy().evaluate(_call_for(a, "carol")).verdict is PolicyVerdict.ALLOW
    await a.w.users.put(a.w.alice.model_copy(update={"group_ids": []}))
    assert a.policy().evaluate(_call_for(a, "carol")).verdict is PolicyVerdict.ASK


async def test_a_rule_keeps_no_value_of_the_call_it_came_from() -> None:
    """The configuration repository keeps its history: a rule holds digests."""
    a = await _world()
    rule = await _allowed(a, AllowScope.EXACT)
    assert "ann@example.com" not in str(rule.model_dump()) and "Hi" not in str(rule.arguments)
    assert "ann@example.com" not in "".join(a.commits)


class _FailedCheck(ApprovalRule):
    """A connector whose own check failed: asked, never liftable."""

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        return PolicyDecision.ask("Its own check failed").model_copy(update={"liftable": False})


async def test_a_question_asked_because_a_check_failed_is_never_skipped() -> None:
    a = await _world()
    await a.rule_store.put(_rule("alice"))
    policy = RuleBasedApprovalPolicy([LiftableRule(_FailedCheck(), a.allow_rules, a.uses)])
    decision = policy.evaluate(_call(a, {}))
    assert decision.verdict is PolicyVerdict.ASK and decision.call is None
