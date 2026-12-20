import asyncio

from aios.approvals.allow_request import AllowRequest
from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.approver_judge import ApproverJudge
from aios.audit.audit_trail import AuditTrail
from aios.audit.config_history import ConfigHistory
from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_call import ApprovalCall
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from tests.config_repo.repo_world import RepoWorld
from tests.fakes.world import World


async def test_a_rule_and_its_removal_are_commits_by_whoever_made_them(tmp_path) -> None:
    w = await World().setup()
    repo = RepoWorld(tmp_path)
    repo.repo.init()
    rules: Collection[AllowRule] = Collection(
        CollectionDefinition(
            name="approval-rules", entity=AllowRule, agent_access=AgentAccess.NONE
        ),
        repo.store,
    )
    writer = AllowRuleWriter(
        rules,
        repo.store.batch,
        ApproverJudge(w.authorizer, list),
        AuditTrail(w.log, w.clock),
        w.clock,
        w.ids,
        lambda: 30,
    )
    approval = Approval(
        id="ap1",
        conversation_id="c1",
        binding=ChannelBinding(channel="fake", address="alice", thread="c1"),
        question="Send?",
        options=["Yes", "No"],
        requester_id="bob",
        call=ApprovalCall(tool_name="mcp__mail__send", tool_input={"to": "x"}, agent="mail"),
        answer="Yes",
        created_at=w.clock.now(),
    )

    async def made() -> AllowRule:
        CurrentAuthor.set(ChangeAuthor(name="Alice", email="alice@example.com"))
        return await writer.make(approval, w.alice, AllowRequest(scope=AllowScope.TOOL))

    rule = await asyncio.create_task(made())
    path = f"approval-rules/{rule.id}.yaml"
    [made_commit] = repo.log(path)
    assert (made_commit["author"], made_commit["email"]) == ("Alice", "alice@example.com")
    assert (
        made_commit["subject"]
        == f"approval-rules/{rule.id}: Alice allows mail send for mail (of bob)"
    )

    async def removed() -> None:
        CurrentAuthor.set(ChangeAuthor(name="Bob", email="bob@example.com"))
        await writer.remove(rule, w.bob)

    await asyncio.create_task(removed())
    assert [c["author"] for c in repo.log(path)] == ["Bob", "Alice"]
    history = await ConfigHistory(repo.repo).entries(10)
    assert [(e.area, e.item, e.actor) for e in history if e.area == "approval-rules"] == [
        ("approval-rules", rule.id, "Bob"),
        ("approval-rules", rule.id, "Alice"),
    ]
