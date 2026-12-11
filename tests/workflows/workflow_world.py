from collections.abc import Callable

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.thread_starter import ThreadStarter
from aios.config.workflows_config import WorkflowsConfig
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.gateway import Gateway
from aios.conversations.turn_canceller import TurnCanceller
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.users.permission_audience import PermissionAudience
from aios.workflows.agent_step_runner import AgentStepRunner
from aios.workflows.approve_step_runner import ApproveStepRunner
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_factory import RunFactory
from aios.workflows.run_places import RunPlaces
from aios.workflows.workflow_executor import WorkflowExecutor
from aios.workflows.workflow_runner import WorkflowRunner
from aios.workflows.workflow_templates import WorkflowTemplates
from aios.workflows.workflow_tool_caller import WorkflowToolCaller
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.world import World


class ThreadChannel(FakeChannel, ThreadStarter):
    """A fake channel that can open threads, like Slack's or the web console's."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.threads = 0

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        self.threads += 1
        return ChannelBinding(channel=self.name, address=address, thread=f"t{self.threads}")


class ScriptedEngine(AgentEngine):
    """Answers each turn with `reply(request)`."""

    def __init__(self, reply: Callable[[TurnRequest], str]) -> None:
        self._reply = reply
        self.requests: list[TurnRequest] = []

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        self.requests.append(request)
        return TurnResult(text=self._reply(request), session_id="s")


class WorkflowWorld:
    """`World` with a web channel and a chat channel that open threads, and the
    workflow engine over them."""

    def __init__(self, reply: Callable[[TurnRequest], str] = lambda r: "ok") -> None:
        self.engine = ScriptedEngine(reply)
        self.world = World(engine=self.engine, timeout_seconds=2)
        self.web = ThreadChannel("web")
        self.chat = ThreadChannel("fake")
        self.world.channels = ChannelDirectory(
            {"web": lambda: self.web, "fake": lambda: self.chat}, ["web", "fake"]
        )
        self.world.approval_service._presenters = self.world.channels
        w = self.world
        self.gateway = Gateway(
            w.users,
            w.authorizer,
            w.resolver,
            w.recorder,
            ConversationLockManager(),
            TurnCanceller(),
            self.engine,
            w.channels,
            w.approval_service,
        )
        self.workflows: Collection[Workflow] = Collection(
            CollectionDefinition(name="workflows", entity=Workflow), w.store
        )
        self.runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-runs", entity=WorkflowRun), w.store
        )
        self.config = WorkflowsConfig()
        self.audience = PermissionAudience(w.authorizer)
        self.templates = WorkflowTemplates()
        places = RunPlaces(w.channels)
        self.conversation = RunConversation(
            places, w.resolver, w.recorder, ConversationDelivery(w.channels)
        )
        self.factory = RunFactory(
            self.workflows, self.audience, w.authorizer, w.ids, w.clock, lambda: self.config
        )
        catalog = AgentCatalog(w.agents, self.audience)
        self.caller = WorkflowToolCaller(
            RuleBasedApprovalPolicy([]), w.approval_service, self.conversation
        )
        self.executor = WorkflowExecutor(
            self.runs,
            w.users,
            [
                AgentStepRunner(self.gateway, catalog, self.audience, places, self.templates),
                ApproveStepRunner(w.approval_service, self.conversation, self.templates),
            ],
            self.factory,
            self.conversation,
            self.templates,
            w.clock,
            lambda: self.config,
        )
        self.runner = WorkflowRunner(
            self.runs, self.factory, self.executor, w.clock, lambda: self.config
        )

    async def setup(self) -> "WorkflowWorld":
        await self.world.setup()
        for name in ("orchestrator", "writer", "checker"):
            await self.world.agents.put(
                Agent(id=name, description=name, prompt="x", available_to=["everyone"])
            )
        return self

    async def add(self, data: dict) -> Workflow:  # type: ignore[type-arg]
        workflow = Workflow.model_validate({"available_to": ["everyone"], **data})
        await self.workflows.put(workflow)
        return workflow

    async def run(self, name: str, inputs: dict | None = None) -> WorkflowRun:  # type: ignore[type-arg]
        run = self.factory.make(name, self.world.alice, inputs or {}, "test")
        await self.runs.put(run)
        return await self.executor.execute(run.id)
