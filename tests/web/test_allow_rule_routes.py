import asyncio

from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.argument_digest import ArgumentDigest
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

TOOL = "mcp__mail__send"


def _policy(c: Console) -> RuleBasedApprovalPolicy:
    w = c.world
    return RuleBasedApprovalPolicy(
        [LiftableRule(ToolApprovalRule(w.permissions), w.allow_rules, w.allow_rule_uses)]
    )


def _call(c: Console, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=TOOL,
        tool_input=tool_input,
        user=c.world.alice,
        conversation_id="c1",
        agent="helper",
    )


async def _ask(c: Console, **kwargs: object) -> tuple[asyncio.Task, str]:
    """A turn of Alice's asking about a call, as the tool gate does."""
    binding = ChannelBinding(channel="web", address=ALICE, thread=f"t{len(kwargs)}")
    conversation = await c.world.resolver.resolve(binding, c.world.alice)
    before = {a.id for a in c.world.approvals.all()}
    kwargs.setdefault("requester_id", "alice")
    asking = asyncio.create_task(
        c.world.approval_service.request(
            conversation.id,
            binding,
            "Send?",
            ["Yes", "No"],
            **kwargs,  # type: ignore[arg-type]
        )
    )
    await asyncio.sleep(0.05)
    [approval] = [a for a in c.world.approvals.all() if a.id not in before]
    return asking, approval.id


async def _asked_about_a_call(c: Console) -> tuple[asyncio.Task, str]:
    c.world.permission_values[TOOL] = ToolApproval.ASK
    decision = _policy(c).evaluate(_call(c, to="ann@example.com", body="Hi"))
    assert decision.call is not None
    return await _ask(c, call=decision.call)


async def test_the_approvals_list_offers_allow_from_now_on(tmp_path) -> None:
    async with Console(tmp_path) as c:
        _, approval_id = await _asked_about_a_call(c)
        response = await c.client.get("/api/approvals", headers=c.headers(ALICE))
        [shown] = (await response.json())["approvals"]
        assert shown["id"] == approval_id
        assert [o["scope"] for o in shown["allow"]] == ["exact", "pattern", "tool"]
        assert shown["arguments"] == ["body", "to"]
        assert shown["configuration"] is False
        assert shown["requester"] == {"id": "alice", "name": "Alice"} and shown["reach"] == "mine"
        assert [r["reach"] for r in shown["reaches"]] == ["person", "everyone"]


async def test_a_yes_with_allow_makes_a_rule_committed_by_the_approver(tmp_path) -> None:
    async with Console(tmp_path) as c:
        asking, approval_id = await _asked_about_a_call(c)
        response = await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes", "allow": {"scope": "pattern", "keys": ["to"], "days": 7}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200
        rule_id = (await response.json())["rule_id"]
        assert await asking == "Yes"
        [rule] = c.world.allow_rule_store.all()
        assert rule.id == rule_id and rule.arguments == {"to": ArgumentDigest.of("ann@example.com")}
        assert c.world.commits == [
            f"Alice: approval-rules/{rule_id}: Alice allows mail send for helper (of Alice) "
            "with the same to"
        ]
        verdict = _policy(c).evaluate(_call(c, to="ann@example.com", body="Other"))
        assert verdict.verdict is PolicyVerdict.ALLOW


async def test_an_allow_that_may_not_be_made_is_refused_before_answering(tmp_path) -> None:
    async with Console(tmp_path) as c:
        asking, approval_id = await _asked_about_a_call(c)
        response = await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes", "allow": {"scope": "pattern", "keys": ["cc"]}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 400
        assert not asking.done()
        asking.cancel()


async def test_the_rules_are_listed_where_each_may_see_them_and_removed_by_their_author(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.APPROVE)
        # Bob answers Alice's questions: they share a team.
        for user in (c.world.users.get("alice"), c.world.users.get("bob")):
            assert user is not None
            await c.world.users.put(user.model_copy(update={"team_ids": ["t1"]}))
        asking, approval_id = await _asked_about_a_call(c)
        await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes", "allow": {"scope": "tool"}},
            headers=c.headers(BOB, write=True),
        )
        await asking
        mine = await (await c.client.get("/api/allow-rules?mine=1", headers=c.headers(BOB))).json()
        [rule] = mine["rules"]
        assert rule["author_id"] == "bob" and rule["removable"] is True
        assert rule["inactive"] is None
        assert rule["description"] == "mail send for helper (of Alice)"
        assert rule["owner_name"] == "Alice"
        assert (await c.client.get("/api/allow-rules", headers=c.headers(BOB))).status == 403
        everything = await c.client.get("/api/allow-rules", headers=c.headers(ALICE))
        assert [r["id"] for r in (await everything.json())["rules"]] == [rule["id"]]
        by_agent = await c.client.get("/api/allow-rules?agent=helper", headers=c.headers(ALICE))
        assert len((await by_agent.json())["rules"]) == 1
        other = await c.client.get("/api/allow-rules?agent=other", headers=c.headers(ALICE))
        assert (await other.json())["rules"] == []
        # Bob loses `approve`: the rule stays listed, but says why it no longer applies.
        group = c.world.groups.get("member")
        assert group is not None
        await c.world.groups.put(
            group.model_copy(update={"permissions": group.permissions - {Permission.APPROVE}})
        )
        listed = await (
            await c.client.get("/api/allow-rules?mine=1", headers=c.headers(BOB))
        ).json()
        assert listed["rules"][0]["inactive"] == "Bob may no longer approve this"
        assert _policy(c).evaluate(_call(c, to="x")).verdict is PolicyVerdict.ASK
        deleted = await c.client.delete(
            f"/api/allow-rules/{rule['id']}", headers=c.headers(BOB, write=True)
        )
        assert deleted.status == 200
        assert c.world.allow_rule_store.all() == []
        assert c.world.commits[-1] == (
            f"Bob: approval-rules/{rule['id']}: Bob removes mail send for helper (of Alice)"
        )


async def test_only_the_author_or_an_administrator_removes_a_rule(tmp_path) -> None:
    async with Console(tmp_path) as c:
        asking, approval_id = await _asked_about_a_call(c)
        await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes", "allow": {"scope": "exact"}},
            headers=c.headers(ALICE, write=True),
        )
        await asking
        [rule] = c.world.allow_rule_store.all()
        refused = await c.client.delete(
            f"/api/allow-rules/{rule.id}", headers=c.headers(BOB, write=True)
        )
        assert refused.status == 403


async def test_approve_all_answers_each_and_leaves_configuration_changes(tmp_path) -> None:
    async with Console(tmp_path) as c:
        first, one = await _ask(c)
        second, two = await _ask(c, approver_permission=Permission.APPROVE, preview=None)
        _, change = await _ask(
            c, change=ApprovalChange(kind="agents", name="helper", action="delete")
        )
        listed = await (await c.client.get("/api/approvals", headers=c.headers(ALICE))).json()
        configuration = {a["id"]: a["configuration"] for a in listed["approvals"]}
        assert configuration == {one: False, two: False, change: True}
        response = await c.client.post(
            "/api/approvals/approve-all",
            json={"ids": [one, two, change]},
            headers=c.headers(ALICE, write=True),
        )
        outcome = await response.json()
        assert (outcome["approved"], outcome["left_for_review"]) == (2, 1)
        assert await first == "Yes" and await second == "Yes"
        entries = await c.world.trail.entries()
        assert {e.item for e in entries if e.area == "approvals"} >= {one, two}


async def test_approve_all_never_answers_what_the_caller_may_not(tmp_path) -> None:
    async with Console(tmp_path) as c:
        asking, approval_id = await _ask(c)
        response = await c.client.post(
            "/api/approvals/approve-all",
            json={"ids": [approval_id]},
            headers=c.headers(BOB, write=True),
        )
        assert (await response.json())["skipped"] == 1
        assert not asking.done()
        asking.cancel()


async def test_a_team_rule_is_listed_for_and_removed_by_its_members(tmp_path) -> None:
    async with Console(tmp_path) as c:
        for user in (c.world.users.get("alice"), c.world.users.get("bob")):
            assert user is not None
            await c.world.users.put(user.model_copy(update={"team_ids": ["t1"]}))
        asking, approval_id = await _asked_about_a_call(c)
        made = await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes", "allow": {"scope": "tool", "reach": "team", "team_id": "t1"}},
            headers=c.headers(ALICE, write=True),
        )
        assert made.status == 200, await made.text()
        await asking
        bobs = await (await c.client.get("/api/allow-rules?mine=1", headers=c.headers(BOB))).json()
        [rule] = bobs["rules"]
        assert rule["reach"] == "team" and rule["removable"] is True
        removed = await c.client.delete(
            f"/api/allow-rules/{rule['id']}", headers=c.headers(BOB, write=True)
        )
        assert removed.status == 200 and c.world.allow_rule_store.all() == []
