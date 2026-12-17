import asyncio
import logging
from typing import Any

from mcp import types

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.channels.web.web_channel import WebChannel
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.turn_answer import TurnAnswer
from aios.conversations.turn_asker import TurnAsker
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.users.audience import Audience
from aios.web.mcp.mcp_connector_tools import McpConnectorTools
from aios.web.mcp.mcp_refusal import McpRefusal
from aios.web.mcp.mcp_wait import Keepalive, McpWait
from aios.web.web_caller import WebCaller

log = logging.getLogger(__name__)

MAX_MESSAGE = 20_000
"""Characters a message may have, as in the console."""
VIA = "mcp"
"""What a conversation started here is marked with (`Conversation.via`)."""
READ_MESSAGES = 10


class McpTools:
    """What ai-os offers an MCP client (`/mcp`), always as the user its token
    belongs to: a conversation is a web conversation of theirs, seen in the console
    like any other, with that user's agents, grants, approvals and budgets.

    - `ask` runs a turn and answers its reply. A turn that waits for an approval
      waits here too, answered in the console or wherever the user gets them; past
      `wait_seconds` the call answers that it is still running, and the turn goes
      on. `read_conversation` fetches the reply later.
    - `list_agents` lists the agents a new conversation may go to.
    - `read_conversation` reads the last messages of one the user may read.
    - the connector tools `mcp.connectors` offers, called directly
      (`McpConnectorTools`).

    A refusal or a failed turn is a tool error, never an exception: the client
    shows it to the model as the tool's answer."""

    def __init__(
        self,
        asker: TurnAsker,
        resolver: ConversationResolver,
        recorder: MessageRecorder,
        channel: WebChannel,
        agents: AgentCatalog,
        audience: Audience,
        wait_seconds: float = 600.0,
        connectors: McpConnectorTools | None = None,
    ) -> None:
        self._connectors = connectors
        self._asker = asker
        self._resolver = resolver
        self._recorder = recorder
        self._channel = channel
        self._agents = agents
        self._audience = audience
        self._wait = wait_seconds
        self._running: set[asyncio.Task[TurnAnswer]] = set()

    async def tools(self, caller: WebCaller) -> list[types.Tool]:
        """Its own tools, then the connector tools offered to `caller`."""
        offered = await self._connectors.tools(caller) if self._connectors else []
        return [*self._own(), *offered]

    @staticmethod
    def _own() -> list[types.Tool]:
        return [
            types.Tool(
                name="ask",
                description=(
                    "Ask ai-os something, or give it a task, as yourself. Starts a new "
                    "conversation, or continues one with `conversation_id`. Answers ai-os's "
                    "reply and the conversation's id. A task that needs an approval waits "
                    "until it is given in the ai-os console or chat."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "message": {"type": "string", "description": "What to ask or do."},
                        "agent": {
                            "type": "string",
                            "description": "A new conversation's agent (see list_agents); "
                            "none: the orchestrator decides.",
                        },
                        "conversation_id": {
                            "type": "string",
                            "description": "Continue this conversation instead of a new one.",
                        },
                    },
                    "required": ["message"],
                },
            ),
            types.Tool(
                name="list_agents",
                description="The agents a new conversation may go straight to.",
                input_schema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="read_conversation",
                description=(
                    "The last messages of a conversation, e.g. to fetch a reply that took "
                    "longer than `ask` waited."
                ),
                input_schema={
                    "type": "object",
                    "properties": {"conversation_id": {"type": "string"}},
                    "required": ["conversation_id"],
                },
            ),
        ]

    async def call(
        self, caller: WebCaller, name: str, arguments: dict[str, Any], keepalive: Keepalive
    ) -> types.CallToolResult:
        try:
            if name == "ask":
                return await self._ask(caller, arguments, keepalive)
            if name == "list_agents":
                return self._list_agents(caller)
            if name == "read_conversation":
                return await self._read(caller, arguments)
            if self._connectors is not None and McpConnectorTools.owns(name):
                return await self._connectors.call(caller, name, arguments, keepalive)
        except McpRefusal as refusal:
            return _error(str(refusal))
        return _error(f"no tool called {name}")

    async def _ask(
        self, caller: WebCaller, arguments: dict[str, Any], keepalive: Keepalive
    ) -> types.CallToolResult:
        if not self._channel.ready:
            raise McpRefusal("the web channel is switched off in ai-os")
        text = str(arguments.get("message") or "").strip()
        if not text:
            raise McpRefusal("`message` is empty")
        if len(text) > MAX_MESSAGE:
            raise McpRefusal(f"`message` is longer than {MAX_MESSAGE} characters")
        conversation_id = arguments.get("conversation_id")
        agent: str | None = None
        if conversation_id:
            binding = await self._binding_of(caller, self._readable(caller, str(conversation_id)))
        else:
            agent = self._agent(caller, arguments.get("agent"))
            binding = self._channel.new_binding(caller.account)
            started = await self._resolver.resolve(binding, caller.user, agent)
            await self._resolver.update(started.id, via=VIA)
        task = asyncio.create_task(self._asker.ask(caller.user, binding, text, agent=agent))
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        if not await self._finished(task, keepalive):
            found = self._resolver.find(binding)
            where = found.id if found else "(not started yet)"
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        text=f"Still running after {int(self._wait)} seconds; it goes on. "
                        f"Fetch the reply with read_conversation. conversation_id: {where}"
                    )
                ],
                structured_content={"conversation_id": where, "running": True},
            )
        try:
            answer = task.result()
        except TurnFailedError as exc:
            return _error(str(exc))
        return types.CallToolResult(
            content=[
                types.TextContent(text=answer.text),
                types.TextContent(text=f"conversation_id: {answer.conversation_id}"),
            ],
            structured_content={"conversation_id": answer.conversation_id, "reply": answer.text},
        )

    async def _finished(self, task: asyncio.Task[TurnAnswer], keepalive: Keepalive) -> bool:
        """Waits for the turn, at most `wait_seconds`; the turn is never cancelled."""
        return await McpWait.until(task, keepalive, self._wait)

    def _list_agents(self, caller: WebCaller) -> types.CallToolResult:
        agents = [
            self._agents.orchestrator(),
            *(
                a
                for a in self._agents.delegates()
                if self._audience.includes(caller.user, a.available_to)
            ),
        ]
        listed = [{"name": a.name, "description": a.description} for a in agents]
        text = "\n".join(f"- {a['name']}: {a['description']}" for a in listed)
        return types.CallToolResult(
            content=[types.TextContent(text=text)], structured_content={"agents": listed}
        )

    async def _read(self, caller: WebCaller, arguments: dict[str, Any]) -> types.CallToolResult:
        conversation = self._readable(caller, str(arguments.get("conversation_id") or ""))
        history = await self._recorder.history(conversation.id)
        shown = [m for m in history if m.role in (MessageRole.USER, MessageRole.ASSISTANT)]
        lines = [f"{m.role.value}: {m.text}" for m in shown[-READ_MESSAGES:]]
        return types.CallToolResult(
            content=[types.TextContent(text="\n\n".join(lines) or "(no messages yet)")]
        )

    def _readable(self, caller: WebCaller, conversation_id: str) -> Conversation:
        conversation = self._resolver.get(conversation_id) if conversation_id else None
        if conversation is None or not conversation.readable_by(caller.user):
            raise McpRefusal("no such conversation")
        return conversation

    async def _binding_of(self, caller: WebCaller, conversation: Conversation) -> ChannelBinding:
        """The caller's web binding of the conversation, attached on first use, as
        when they write in it in the console."""
        for binding in conversation.bindings:
            if (
                binding.channel == caller.account.channel
                and binding.address == caller.account.address
            ):
                return binding
        binding = ChannelBinding(
            channel=caller.account.channel, address=caller.account.address, thread=conversation.id
        )
        await self._resolver.attach(conversation, binding)
        return binding

    def _agent(self, caller: WebCaller, name: object) -> str | None:
        wanted = str(name).strip() if name else None
        if wanted in (None, "", AgentCatalog.ORCHESTRATOR):
            return None
        try:
            agent = self._agents.main(wanted)
        except AgentUnavailableError as exc:
            raise McpRefusal(str(exc)) from exc
        if not self._audience.includes(caller.user, agent.available_to):
            raise McpRefusal(f"the agent {wanted} is not available to you")
        return wanted


def _error(text: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(text=text)], is_error=True)
