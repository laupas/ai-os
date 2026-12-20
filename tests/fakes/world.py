from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aios.approvals.allow_rule_uses import AllowRuleUses
from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.allow_rules import AllowRules
from aios.approvals.approval_audit import ApprovalAudit
from aios.approvals.approval_batcher import ApprovalBatcher
from aios.approvals.approval_service import ApprovalService
from aios.approvals.approver_check import ApproverCheck
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.permission_settings import PermissionSettings
from aios.audit.audit_trail import AuditTrail
from aios.channels.channel_directory import ChannelDirectory
from aios.common.id_generator import IdGenerator
from aios.config_repo.current_author import CurrentAuthor
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.conversation_observer import ConversationObserver
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.gateway import Gateway
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.turn_canceller import TurnCanceller
from aios.engine.agent_engine import AgentEngine
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.group import Group
from aios.entities.users.right_activation import RightActivation
from aios.entities.users.role import Role
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.steering.steering_inbox import SteeringInbox
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.users.authorizer import Authorizer
from aios.users.default_groups import DefaultGroups
from tests.fakes.all_activated import AllActivated
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_engine import FakeEngine


class World:
    """The real core objects over in-memory storage, with fakes at the edges.

    Users: Alice (owner, account fake:alice) and Bob (no role, fake:bob).
    """

    def __init__(
        self,
        engine: AgentEngine | None = None,
        timeout_seconds: float = 5,
        observers: list[ConversationObserver] | None = None,
    ) -> None:
        self.store = InMemoryDocumentStore()
        self.log = InMemoryAppendLog()
        self.clock = FakeClock()
        self.ids = IdGenerator()
        self.users: Collection[User] = Collection(
            CollectionDefinition(name="users", entity=User, agent_access=AgentAccess.WRITE),
            self.store,
        )
        self.roles: Collection[Role] = Collection(
            CollectionDefinition(name="roles", entity=Role), self.store
        )
        self.groups: Collection[Group] = Collection(
            CollectionDefinition(name="groups", entity=Group), self.store
        )
        self.teams: Collection[Team] = Collection(
            CollectionDefinition(name="teams", entity=Team), self.store
        )
        self.conversations: Collection[Conversation] = Collection(
            CollectionDefinition(name="conversations", entity=Conversation), self.store
        )
        self.approvals: Collection[Approval] = Collection(
            CollectionDefinition(name="approvals", entity=Approval), self.store
        )
        self.registry = CollectionRegistry(
            [self.users, self.roles, self.groups, self.conversations, self.approvals]
        )
        # `permissions` in aios.yaml, and the agents whose own ones count.
        self.permission_values: dict[str, ToolApproval | DataAccess] = {}
        self.agents: Collection[Agent] = Collection(
            CollectionDefinition(name="agents", entity=Agent), self.store
        )
        self.configurable = ConfigurableCollections()
        self.permissions = PermissionSettings(
            lambda: self.permission_values, self.agents, self.configurable
        )
        self.right_activations: Collection[RightActivation] = Collection(
            CollectionDefinition(name="right-activations", entity=RightActivation), self.store
        )
        self.activations = AllActivated(self.right_activations, self.clock)
        self.authorizer = Authorizer(self.groups, self.activations)
        self.channel = FakeChannel()
        self.channels = ChannelDirectory({"fake": lambda: self.channel}, ["fake"])
        self.approver_checks: list[ApproverCheck] = []
        # Everything approvals have: standing rules, their audit, batches.
        self.trail = AuditTrail(self.log, self.clock)
        self.allow_rule_store: Collection[AllowRule] = Collection(
            CollectionDefinition(name="approval-rules", entity=AllowRule), self.store
        )
        self.approval_batches: Collection[ApprovalBatch] = Collection(
            CollectionDefinition(name="approval-batches", entity=ApprovalBatch), self.store
        )
        self.judge = ApproverJudge(self.authorizer, lambda: self.approver_checks, self.users)
        self.allow_rule_uses = AllowRuleUses(self.trail)
        self.allow_rules = AllowRules(
            self.allow_rule_store, self.users, self.judge, self.clock, self.conversations
        )
        self.commits: list[str] = []
        """`<author>: <message>` of each commit a standing rule made."""
        self.allow_rule_writer = AllowRuleWriter(
            self.allow_rule_store,
            self._commit,
            self.judge,
            self.trail,
            self.clock,
            self.ids,
            lambda: 30,
            self.users,
        )
        self.approval_service = ApprovalService(
            self.approvals,
            self.users,
            self.authorizer,
            self.channels,
            self.clock,
            self.ids,
            lambda: timeout_seconds,
            checks=lambda: self.approver_checks,
            judge=self.judge,
            audit=ApprovalAudit(self.trail, self.users),
            rules=self.allow_rule_writer,
            batcher=ApprovalBatcher(
                self.approvals, self.approval_batches, self.channels, self.clock, self.ids
            ),
            batches=self.approval_batches,
        )
        self.resolver = ConversationResolver(self.conversations, self.clock, self.ids)
        self.recorder = MessageRecorder(self.log, self.clock, self.ids)
        self.engine = engine or FakeEngine()
        self.steering = SteeringInbox()
        if isinstance(self.engine, FakeEngine) and self.engine.steering is None:
            self.engine.steering = self.steering
        self.gateway = Gateway(
            self.users,
            self.authorizer,
            self.resolver,
            self.recorder,
            ConversationLockManager(),
            TurnCanceller(),
            self.engine,
            self.channels,
            self.approval_service,
            observers=observers,
            steering=self.steering,
        )
        self.alice = User(
            id="alice",
            name="Alice",
            accounts=[
                ChannelAccount(channel="fake", address="alice"),
                ChannelAccount(channel="signal", address="+41000000001"),
            ],
            group_ids=[DefaultGroups.OWNER],
        )
        self.bob = User(
            id="bob",
            name="Bob",
            aliases=["Edi"],
            accounts=[
                ChannelAccount(channel="fake", address="bob"),
                ChannelAccount(channel="signal", address="+41000000002"),
            ],
        )

    @asynccontextmanager
    async def _commit(self, message: str) -> AsyncIterator[None]:
        yield
        self.commits.append(f"{CurrentAuthor.get().name}: {message}")

    async def setup(self) -> "World":
        for group in DefaultGroups().all():
            await self.groups.put(group)
        await self.users.put(self.alice)
        await self.users.put(self.bob)
        return self
