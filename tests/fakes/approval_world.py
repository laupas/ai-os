import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aios.approvals.allow_rule_uses import AllowRuleUses
from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.allow_rules import AllowRules
from aios.approvals.approval_audit import ApprovalAudit
from aios.approvals.approval_batcher import ApprovalBatcher
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.approval_service import ApprovalService
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.kept_rule import KeptRule
from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.audit.audit_trail import AuditTrail
from aios.channels.channel_directory import ChannelDirectory
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from tests.fakes.fake_button_channel import FakeButtonChannel
from tests.fakes.world import World

BINDING = ChannelBinding(channel="buttons", address="alice", thread="c1")


class ApprovalWorld:
    """`World`'s core with everything approvals have: standing rules, the audit,
    and batches, over a channel with buttons (`buttons`) besides `fake`.

    Users: Alice (owner), Bob (no group), Carol (group `approvers`: approve only).
    Bob and Carol share the team `t1`, so Carol answers Bob's tool questions
    (`approve_team`); a question is asked for Bob unless told otherwise."""

    def __init__(self) -> None:
        self.w = w = World()
        self.buttons = FakeButtonChannel()
        self.channels = ChannelDirectory(
            {"fake": lambda: w.channel, "buttons": lambda: self.buttons}, ["fake", "buttons"]
        )
        self.trail = AuditTrail(w.log, w.clock)
        self.rule_store: Collection[AllowRule] = self._collection("approval-rules", AllowRule)
        self.batches: Collection[ApprovalBatch] = self._collection(
            "approval-batches", ApprovalBatch
        )
        self.judge = ApproverJudge(w.authorizer, lambda: w.approver_checks, w.users)
        self.uses = AllowRuleUses(self.trail)
        self.allow_rules = AllowRules(
            self.rule_store, w.users, self.judge, w.clock, w.conversations
        )
        self.commits: list[str] = []
        self.writer = AllowRuleWriter(
            self.rule_store,
            self._commit,
            self.judge,
            self.trail,
            w.clock,
            w.ids,
            lambda: 30,
            w.users,
        )
        self.service = ApprovalService(
            w.approvals,
            w.users,
            w.authorizer,
            self.channels,
            w.clock,
            w.ids,
            lambda: 5,
            w.conversations,
            judge=self.judge,
            audit=ApprovalAudit(self.trail, w.users),
            rules=self.writer,
            batcher=ApprovalBatcher(w.approvals, self.batches, self.channels, w.clock, w.ids),
            batches=self.batches,
        )
        self.carol = User(
            id="carol",
            name="Carol",
            accounts=[
                ChannelAccount(channel="fake", address="carol"),
                ChannelAccount(channel="buttons", address="carol"),
            ],
            group_ids=["approvers"],
            team_ids=["t1"],
        )

    def _collection(self, name: str, entity: type) -> Collection:
        return Collection(
            CollectionDefinition(name=name, entity=entity, agent_access=AgentAccess.NONE),
            self.w.store,
        )

    @asynccontextmanager
    async def _commit(self, message: str) -> AsyncIterator[None]:
        yield
        self.commits.append(f"{CurrentAuthor.get().name}: {message}")

    async def setup(self) -> "ApprovalWorld":
        await self.w.setup()
        await self.w.groups.put(
            Group(id="approvers", name="Approvers", permissions={Permission.APPROVE})
        )
        await self.w.users.put(self.carol)
        await self.w.users.put(self.w.bob.model_copy(update={"team_ids": ["t1"]}))
        alice = self.w.alice.model_copy(
            update={
                "accounts": [
                    *self.w.alice.accounts,
                    ChannelAccount(channel="buttons", address="alice"),
                ]
            }
        )
        await self.w.users.put(alice)
        return self

    def policy(self, *kept: ApprovalRule) -> RuleBasedApprovalPolicy:
        """Kept rules first, then the tools set to `ask`, as ai-os orders them."""
        ask = LiftableRule(ToolApprovalRule(self.w.permissions), self.allow_rules, self.uses)
        return RuleBasedApprovalPolicy([*(KeptRule(r) for r in kept), ask])

    async def conversation(self, cid: str, *participants: str) -> Conversation:
        now = self.w.clock.now()
        return await self.w.conversations.put(
            Conversation(
                id=cid,
                participants=list(participants),
                bindings=[BINDING.model_copy(update={"thread": cid})],
                created_at=now,
                updated_at=now,
            )
        )

    async def ask(
        self, cid: str = "c1", **kwargs: object
    ) -> tuple["asyncio.Task[str | None]", Approval]:
        """Starts a question like a turn does and answers the stored approval."""
        before = {a.id for a in self.w.approvals.all()}
        binding = BINDING.model_copy(update={"thread": cid})
        kwargs.setdefault("requester_id", "bob")
        task = asyncio.create_task(
            self.service.request(cid, binding, "Allow it?", ["Yes", "No"], **kwargs)  # type: ignore[arg-type]
        )
        for _ in range(50):
            await asyncio.sleep(0)
            new = [a for a in self.w.approvals.all() if a.id not in before]
            if new:
                await asyncio.sleep(0)
                return task, self.w.approvals.get(new[0].id) or new[0]
        raise AssertionError("no approval was stored")

    async def audit(self) -> list[str]:
        await self.uses.settled()
        return [f"{e.area}|{e.item}|{e.actor}|{e.detail}" for e in await self.trail.entries()]
