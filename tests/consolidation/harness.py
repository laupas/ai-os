import json

from aios.audit.audit_trail import AuditTrail
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.thread_starter import ThreadStarter
from aios.common.secret_scanner import SecretScanner
from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.consolidation.consolidation_applier import ConsolidationApplier
from aios.consolidation.consolidation_approvers import ConsolidationApprovers
from aios.consolidation.consolidation_decider import ConsolidationDecider
from aios.consolidation.consolidation_input import ConsolidationInput
from aios.consolidation.consolidation_job import ConsolidationJob
from aios.consolidation.consolidation_plan_parser import ConsolidationPlanParser
from aios.consolidation.consolidation_prompt import ConsolidationPrompt
from aios.consolidation.consolidation_retention import ConsolidationRetention
from aios.consolidation.consolidation_state_file import ConsolidationStateFile
from aios.consolidation.consolidation_summary import ConsolidationSummary
from aios.consolidation.consolidation_turn import ConsolidationTurn
from aios.consolidation.user_consolidation import UserConsolidation
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.thread_opener import ThreadOpener
from aios.conversations.turn_canceller import TurnCanceller
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.conversations.message_role import MessageRole
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_kind import MemoryKind
from aios.entities.memories.memory_version import MemoryVersion
from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.users.permission import Permission
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.workflows.run_places import RunPlaces
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.world import World


class StartingChannel(FakeChannel, ThreadStarter):
    """A channel that can open a thread, and remembers what each was opened with."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.opened: list[str] = []

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        self.opened.append(text)
        return ChannelBinding(channel=self.name, address=address, thread=f"t{len(self.opened)}")


class PlanEngine(AgentEngine):
    """Plays the `memory` agent: answers each turn with the plan it was given, and
    remembers what it was asked and in which conversation."""

    def __init__(self) -> None:
        self.reply = "```json\n{}\n```"
        self.requests: list[TurnRequest] = []
        self.world: World | None = None
        self.marks: list[str | None] = []
        self.fail: Exception | None = None

    def plan(self, **plan: object) -> None:
        self.reply = f"Here is the plan.\n```json\n{json.dumps(plan)}\n```"

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        assert self.world is not None
        self.requests.append(request)
        stored = self.world.conversations.get(request.conversation.id)
        self.marks.append(stored.trigger_id if stored else None)
        if self.fail is not None:
            raise self.fail
        metrics = TurnMetrics(tokens=TokenCounts(input=900, output=80), cost_usd=0.02)
        return TurnResult(text=self.reply, metrics=metrics)


class Harness:
    """Memory consolidation over in-memory storage, with the real gateway, a web
    console to run hidden in and a chat channel to be told on. Alice is an owner;
    Bob chats as a member; both are in the team `sales`."""

    def __init__(self, tmp_path) -> None:  # type: ignore[no-untyped-def]
        self.engine = PlanEngine()
        self.world = World(self.engine)
        self.engine.world = self.world
        self.web, self.slack = StartingChannel("web"), StartingChannel("fake")
        self.config = MemoryConsolidationConfig(enabled=True)
        self.tmp_path = tmp_path

    async def setup(self) -> "Harness":
        w = self.world
        await w.setup()
        w.channels = ChannelDirectory(
            {"web": lambda: self.web, "fake": lambda: self.slack}, ["web", "fake"]
        )
        w.gateway._channels = w.channels  # noqa: SLF001
        w.gateway._delivery = ConversationDelivery(w.channels)  # noqa: SLF001
        alice = w.users.get("alice")
        bob = w.users.get("bob")
        assert alice is not None and bob is not None
        await w.users.put(alice.model_copy(update={"team_ids": ["sales"]}))
        await w.users.put(bob.model_copy(update={"group_ids": ["member"], "team_ids": ["sales"]}))
        self.memories: Collection[Memory] = Collection(
            CollectionDefinition(
                name="memories",
                entity=Memory,
                agent_access=AgentAccess.WRITE,
                agent_writes_need_approval=False,
                write_permission=Permission.MANAGE_SHARED_MEMORIES,
                owner_field="user_id",
                team_field="team_id",
            ),
            w.store,
        )
        self.versions: Collection[MemoryVersion] = Collection(
            CollectionDefinition(name="memory-versions", entity=MemoryVersion), w.store
        )
        self.passes: Collection[ConsolidationPass] = Collection(
            CollectionDefinition(name="memory-consolidations", entity=ConsolidationPass), w.store
        )
        self.trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.scanner = SecretScanner()
        self.applier = ConsolidationApplier(
            self.memories, self.versions, self.passes, self.trail, w.clock, w.ids
        )
        self.approvers = ConsolidationApprovers(w.authorizer, self.memories)
        self.input = ConsolidationInput(
            w.conversations, w.recorder, self.memories, w.users, self.scanner
        )
        self.turn = ConsolidationTurn(
            w.conversations,
            RunPlaces(w.channels),
            w.resolver,
            w.gateway,
            ConversationDeleter(w.conversations, w.recorder, TurnCanceller()),
        )
        self.consolidation = UserConsolidation(
            self.passes,
            self.input,
            ConsolidationPrompt(),
            self.turn,
            ConsolidationPlanParser(),
            ConsolidationDecider(self.scanner, w.ids),
            self.applier,
            ConsolidationSummary(ThreadOpener(w.channels), "https://aios.example"),
            w.clock,
            w.ids,
        )
        self.job = ConsolidationJob(
            w.users,
            w.authorizer,
            self.consolidation,
            self.turn,
            ConsolidationRetention(self.passes, self.versions),
            ConsolidationStateFile(self.tmp_path / "memory-consolidation.json"),
            w.clock,
            lambda: self.config,
            lambda: "Europe/Zurich",
            tick_seconds=0,
        )
        return self

    def user(self, user_id: str):  # type: ignore[no-untyped-def]
        user = self.world.users.get(user_id)
        assert user is not None
        return user

    async def opt_in(self, user_id: str) -> None:
        user = self.user(user_id)
        await self.world.users.put(user.model_copy(update={"memory_auto_apply": True}))

    async def chat(
        self,
        conversation_id: str,
        user_id: str,
        *lines: str,
        hidden: bool = False,
        team_ids: list[str] | None = None,
        visitor: str | None = None,
    ) -> None:
        """A conversation of `user_id` with `lines`, alternately theirs and ai-os's."""
        w = self.world
        now = w.clock.now()
        context = ConversationContext(source="embed", visitor=visitor) if visitor else None
        await w.conversations.put(
            Conversation(
                id=conversation_id,
                title=conversation_id,
                participants=[user_id],
                team_ids=team_ids or [],
                hidden=hidden,
                context=context,
                created_at=now,
                updated_at=now,
            )
        )
        for i, line in enumerate(lines):
            role = MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT
            author = user_id if role is MessageRole.USER else None
            await w.recorder.record(conversation_id, role, line, "fake", author)
        stored = w.conversations.get(conversation_id)
        assert stored is not None
        await w.conversations.put(stored.model_copy(update={"updated_at": w.clock.now()}))

    async def memory(
        self,
        memory_id: str,
        text: str,
        user_id: str | None = "alice",
        team_id: str | None = None,
        kind: MemoryKind = MemoryKind.PREFERENCE,
        subject: str | None = None,
    ) -> Memory:
        return await self.memories.put(
            Memory(
                id=memory_id,
                user_id=user_id,
                team_id=team_id,
                kind=kind,
                subject=subject,
                text=text,
                created_at=self.world.clock.now(),
            )
        )

    async def run(self, user_id: str = "alice") -> ConsolidationPass:
        return await self.consolidation.run(self.user(user_id), self.config)

    def prompt(self) -> str:
        return self.engine.requests[-1].text

    def stored(self) -> str:
        """Everything a pass keeps, as text: the memories, the versions, the passes."""
        documents = [*self.memories.all(), *self.versions.all(), *self.passes.all()]
        return "\n".join(d.model_dump_json() for d in documents)
