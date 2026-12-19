import logging
from contextlib import nullcontext

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.engine.agent_engine import AgentEngine
from aios.engine.turn_request import TurnRequest
from aios.entities.agents.agent import Agent
from aios.entities.conversations.conversation import Conversation
from aios.entities.runners.host_access import HostAccess
from aios.entities.runners.remote_session import RemoteSession
from aios.entities.users.user import User
from aios.progress.progress_event import ProgressEvent
from aios.storage.collection import Collection
from aios.tools.remote_agents import RemoteAgents
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.users.audience import Audience

log = logging.getLogger(__name__)


class RunnerDelegation(RemoteAgents):
    """Runs a delegated task as a turn of its own whose main agent is the remote
    agent, in the same conversation and for the same user: the engine places it
    on a runner, and the permission gate and approvals work as for any turn.

    The session it leaves is kept per conversation and agent (`RemoteSession`),
    so the next task in this conversation continues it.

    What the remote agent does shows in the delegating turn's progress. While it
    works, the delegating turn only waits: its clock stands still (the remote turn
    has a limit of its own) and its slot here goes to another turn.
    """

    def __init__(
        self,
        agents: AgentCatalog,
        engine: AgentEngine,
        conversations: Collection[Conversation],
        sessions: Collection[RemoteSession],
        audience: Audience,
    ) -> None:
        self._agents = agents
        self._engine = engine
        self._conversations = conversations
        self._sessions = sessions
        self._audience = audience

    def available_to(self, user: User) -> list[Agent]:
        return [a for a in self._agents.delegates_for(user) if a.remote]

    async def run(self, agent: str, task: str, context: ToolContext) -> str:
        if context.host is not None and context.host.access is not HostAccess.SANDBOX:
            raise ToolError("An agent on a runner hands no work on outside the sandbox.")
        spec = self._agents.get(agent)
        if spec is None or not spec.enabled or not spec.remote:
            raise ToolError(f"{agent or 'That agent'} is not an agent that runs on a runner.")
        if not self._audience.includes(context.user, spec.available_to):
            raise ToolError(f"{agent} is not available to {context.user.name}.")
        conversation = self._conversations.get(context.conversation_id)
        if conversation is None:
            raise ToolError("The conversation is gone.")
        key = f"{conversation.id}.{spec.id}"
        known = self._sessions.get(key)
        request = TurnRequest(
            conversation=conversation.model_copy(
                update={"agent": spec.id, "agent_session_id": known.session_id if known else None}
            ),
            user=context.user,
            binding=context.binding,
            text=task,
            own_history=False,
            steerable=context.steerable,
        )

        async def forward(event: ProgressEvent) -> None:
            if context.progress is not None:
                await context.progress(
                    event.model_copy(update={"label": f"{spec.name}: {event.label}"})
                )

        try:
            async with (
                context.deadline.waiting() if context.deadline is not None else nullcontext(),
                context.slot.lend() if context.slot is not None else nullcontext(),
            ):
                result = await self._engine.run_turn(request, forward)
        except AgentUnavailableError as exc:
            raise ToolError(str(exc)) from exc
        except TimeoutError as exc:
            raise ToolError(f"{agent} took too long: {exc}") from exc
        except Exception as exc:
            log.exception("the remote agent %s failed", agent)
            raise ToolError(f"{agent} failed: {exc}") from exc
        if result.session_id:
            await self._sessions.put(RemoteSession(id=key, session_id=result.session_id))
        return result.text or f"{agent} finished without an answer."
