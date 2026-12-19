from datetime import UTC, datetime, timedelta

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.channels.web.web_channel import WebChannel
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.web.conversation_chat import ConversationChat
from aios.web.conversation_teams_request import ConversationTeamsRequest
from aios.web.image_upload import MAX_MESSAGE_BYTES
from aios.web.message_request import MessageRequest
from aios.web.prune_request import PruneRequest
from aios.web.request_body import RequestBody
from aios.web.start_conversation_request import StartConversationRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class ConversationRoutes(WebRoutes):
    """Lists, reads, watches and deletes conversations, and chats in the web ones.

    Everyone sees, writes in and may delete the conversations they take part in;
    administrators all of them. A participant may share a conversation with teams
    of their own: the members then see it, with its artifacts, and writing in it
    makes them participants. Only a participant deletes it.

    A conversation is the unit, not a channel: writing here into one that lives in
    a Slack thread attaches the caller's web binding to it, so the reply goes to
    both places and the message is mirrored into Slack.

    A new conversation may go straight to one agent instead of the orchestrator;
    it stays with that agent, whose grants and approvals apply as always.
    """

    def __init__(
        self,
        conversations: Collection[Conversation],
        users: Collection[User],
        resolver: ConversationResolver,
        recorder: MessageRecorder,
        channel: WebChannel,
        chat: ConversationChat,
        deleter: ConversationDeleter,
        agents: AgentCatalog,
        audience: Audience,
        teams: Collection[Team] | None = None,
    ) -> None:
        self._teams = teams
        self._conversations = conversations
        self._users = users
        self._resolver = resolver
        self._recorder = recorder
        self._channel = channel
        self._chat = chat
        self._deleter = deleter
        self._agents = agents
        self._audience = audience

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/conversations", self._list)
        app.router.add_get("/api/chat/agents", self._chat_agents)
        app.router.add_post("/api/conversations", self._start)
        app.router.add_post("/api/conversations/prune", self._prune)
        app.router.add_delete("/api/conversations/{id}", self._delete)
        app.router.add_get("/api/conversations/{id}", self._read)
        app.router.add_post("/api/conversations/{id}/messages", self._say)
        app.router.add_post("/api/conversations/{id}/stop", self._stop)
        app.router.add_put("/api/conversations/{id}/teams", self._share)
        app.router.add_get("/api/conversations/{id}/events", self._events)
        app.router.add_get("/api/conversations/{id}/images/{image}", self._image)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        # A quiet trigger run's conversation shows only once it has something to say.
        visible = [
            c for c in self._conversations.all() if not c.hidden and self._may_read(caller, c)
        ]
        # `trigger`: only those a trigger's run started; `any` for every trigger.
        trigger = request.query.get("trigger")
        if trigger == "any":
            visible = [c for c in visible if c.trigger_id is not None]
        elif trigger:
            visible = [c for c in visible if c.trigger_id == trigger]
        # `goal`: only those that belong to that goal (`ConversationGoalRoutes`).
        if goal := request.query.get("goal"):
            visible = [c for c in visible if c.goal_id == goal]
        visible.sort(key=lambda c: c.updated_at, reverse=True)
        try:
            limit = max(1, min(int(request.query.get("limit", "100")), 500))
        except ValueError as exc:
            raise web.HTTPBadRequest(text="limit is a number") from exc
        rows = await self._chat.rows(visible[:limit], self._channel.ready)
        return web.json_response({"conversations": rows})

    async def _read(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        conversation = self._visible(caller, request)
        return web.json_response(await self._chat.read(conversation, self._channel.ready))

    async def _start(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        self._require_chat()
        body = await RequestBody.parse(request, StartConversationRequest, MAX_MESSAGE_BYTES)
        agent = None if body.agent in (None, AgentCatalog.ORCHESTRATOR) else body.agent
        try:
            main = self._agents.main(agent)
        except AgentUnavailableError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        if agent is not None and not self._audience.includes(caller.user, main.available_to):
            raise web.HTTPForbidden(text=f"the agent {agent} is not available to you")
        binding = self._channel.new_binding(caller.account)
        conversation = await self._resolver.resolve(binding, caller.user, agent)
        images = [i.inbound() for i in body.images]
        files = [f.inbound() for f in body.files]
        self._channel.submit(binding, caller.account, body.text, body.voice, images, files)
        return web.json_response({"id": conversation.id}, status=201)

    async def _chat_agents(self, request: web.Request) -> web.Response:
        """Who a new conversation can be started with: the agents available to the
        caller."""
        caller = WebAuth.caller(request)
        agents = [
            self._agents.orchestrator(),
            *(
                a
                for a in self._agents.delegates()
                if self._audience.includes(caller.user, a.available_to)
            ),
        ]
        return web.json_response(
            {"agents": [{"name": a.name, "description": a.description} for a in agents]}
        )

    async def _say(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        self._require_chat()
        binding = await self._web_binding(caller, self._visible(caller, request))
        body = await RequestBody.parse(request, MessageRequest, MAX_MESSAGE_BYTES)
        images = [i.inbound() for i in body.images]
        files = [f.inbound() for f in body.files]
        self._channel.submit(binding, caller.account, body.text, body.voice, images, files)
        return web.json_response({"ok": True}, status=202)

    async def _stop(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        self._require_chat()
        binding = await self._web_binding(caller, self._visible(caller, request))
        return web.json_response({"stopped": await self._channel.cancel(binding, caller.account)})

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        conversation = self._visible(caller, request)
        if not self._takes_part(caller, conversation):
            raise web.HTTPForbidden(text="only those who take part in it delete it")
        await self._deleter.delete(conversation.id)
        return web.json_response({"ok": True})

    async def _share(self, request: web.Request) -> web.Response:
        """Sets the teams the conversation is shared with. A participant adds only
        teams of their own; any participant may take a team away."""
        caller = WebAuth.caller(request)
        conversation = self._visible(caller, request)
        if not self._takes_part(caller, conversation):
            raise web.HTTPForbidden(text="only those who take part in it share it")
        body = await RequestBody.parse(request, ConversationTeamsRequest)
        wanted = list(dict.fromkeys(body.team_ids))
        unknown = [t for t in wanted if self._teams is None or self._teams.get(t) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such team: {', '.join(unknown)}")
        added = set(wanted) - set(conversation.team_ids)
        foreign = [
            t
            for t in sorted(added)
            if t not in caller.user.team_ids and not caller.can(Permission.ADMINISTER)
        ]
        if foreign:
            raise web.HTTPForbidden(text=f"not a team of yours: {', '.join(foreign)}")
        await self._conversations.put(conversation.model_copy(update={"team_ids": wanted}))
        return web.json_response({"team_ids": wanted})

    async def _prune(self, request: web.Request) -> web.Response:
        """Deletes the conversations the caller takes part in with nothing new for `days`."""
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, PruneRequest)
        cutoff = datetime.now(UTC) - timedelta(days=body.days)
        deleted = 0
        # Only the caller's own, an administrator's too: theirs to clear, not everyone's.
        mine = [c for c in self._conversations.all() if caller.user.id in c.participants]
        for conversation in mine:
            history = await self._recorder.history(conversation.id)
            last = history[-1].created_at if history else conversation.updated_at
            if last < cutoff:
                await self._deleter.delete(conversation.id)
                deleted += 1
        return web.json_response({"deleted": deleted})

    async def _events(self, request: web.Request) -> web.StreamResponse:
        caller = WebAuth.caller(request)
        return await self._chat.stream(request, self._visible(caller, request))

    async def _image(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        conversation = self._visible(caller, request)
        return await self._chat.image(conversation, request.match_info["image"])

    def _visible(self, caller: WebCaller, request: web.Request) -> Conversation:
        conversation = self._conversations.get(request.match_info["id"])
        if conversation is None or not self._may_read(caller, conversation):
            raise web.HTTPNotFound(text="no such conversation")
        return conversation

    @staticmethod
    def _may_read(caller: WebCaller, conversation: Conversation) -> bool:
        return caller.can(Permission.ADMINISTER) or conversation.readable_by(caller.user)

    @staticmethod
    def _takes_part(caller: WebCaller, conversation: Conversation) -> bool:
        return caller.can(Permission.ADMINISTER) or caller.user.id in conversation.participants

    async def _web_binding(self, caller: WebCaller, conversation: Conversation) -> ChannelBinding:
        """The caller's web binding of the conversation, attached on first use."""
        binding = self._find_own_binding(caller, conversation)
        if binding is None:
            binding = ChannelBinding(
                channel=caller.account.channel,
                address=caller.account.address,
                thread=conversation.id,
            )
            await self._resolver.attach(conversation, binding)
        return binding

    @staticmethod
    def _find_own_binding(caller: WebCaller, conversation: Conversation) -> ChannelBinding | None:
        return next(
            (
                b
                for b in conversation.bindings
                if b.channel == caller.account.channel and b.address == caller.account.address
            ),
            None,
        )

    def _require_chat(self) -> None:
        if not self._channel.ready:
            raise web.HTTPServiceUnavailable(text="the web channel is not enabled in config.yaml")
