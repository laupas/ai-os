from aiohttp import web

from aios.approvals.approval_service import ApprovalService
from aios.channels.embed.embed_channel import EmbedChannel
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.inbound_image import InboundImage
from aios.entities.approvals.approval import Approval
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.tokens.api_tokens import CURRENT_TOKEN, PUBLIC_ID
from aios.web.answer_request import AnswerRequest
from aios.web.approval_file_reader import ApprovalFileReader
from aios.web.audio_transcription import AudioTranscription
from aios.web.conversation_chat import ConversationChat
from aios.web.embed.embed_access import EmbedAccess
from aios.web.embed.embed_context_reader import EmbedContextReader
from aios.web.embed.embed_start_request import EmbedStartRequest
from aios.web.image_upload import MAX_MESSAGE_BYTES, ImageUpload
from aios.web.message_request import MessageRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

LIMIT = 50


class EmbedChatRoutes(WebRoutes):
    """Chatting in an embedded chat's frame, signed in by `EmbedAuth`.

    A caller sees only their own conversations of this embed: those they take part
    in and that were started here, administrators included. In an anonymous embed
    every visitor is the same guest user, so there a conversation is only the
    session's that started it (`ConversationContext.visitor`). Every new one goes to
    the embed's agent, with the context the page gave (`EmbedContextReader`). Only
    approvals of those conversations can be answered here.

    Images and the microphone only where the embed allows them (`allow_images`,
    `allow_voice`); the microphone also takes the caller's `voice` right.
    """

    def __init__(
        self,
        access: EmbedAccess,
        conversations: Collection[Conversation],
        resolver: ConversationResolver,
        channel: EmbedChannel,
        chat: ConversationChat,
        approvals: Collection[Approval],
        service: ApprovalService,
        context: EmbedContextReader,
        files: ApprovalFileReader,
        transcription: AudioTranscription | None = None,
    ) -> None:
        self._access = access
        self._conversations = conversations
        self._resolver = resolver
        self._channel = channel
        self._chat = chat
        self._approvals = approvals
        self._service = service
        self._context = context
        self._files = files
        self._transcription = transcription

    def register(self, app: web.Application) -> None:
        app.router.add_get("/embed/{id}/conversations", self._list)
        app.router.add_post("/embed/{id}/conversations", self._start)
        app.router.add_get("/embed/{id}/conversations/{cid}", self._read)
        app.router.add_post("/embed/{id}/conversations/{cid}/messages", self._say)
        app.router.add_post("/embed/{id}/conversations/{cid}/stop", self._stop)
        app.router.add_get("/embed/{id}/conversations/{cid}/events", self._events)
        app.router.add_get("/embed/{id}/conversations/{cid}/images/{image}", self._image)
        app.router.add_post("/embed/{id}/approvals/{aid}", self._answer)
        app.router.add_get("/embed/{id}/approvals/{aid}/file", self._file)
        app.router.add_get("/embed/{id}/voice", self._voice)
        app.router.add_post("/embed/{id}/voice/transcriptions", self._transcribe)

    async def _list(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        own = [c for c in self._conversations.all() if self._own(caller, embed, c, request)]
        own.sort(key=lambda c: c.updated_at, reverse=True)
        rows = await self._chat.rows(own[:LIMIT], self._channel.ready)
        return web.json_response({"conversations": rows})

    async def _start(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        self._require_channel()
        body = await RequestBody.parse(request, EmbedStartRequest, MAX_MESSAGE_BYTES)
        images = self._images(embed, body.images)
        context = self._context.read(embed, body.page, self._visitor(embed, request))
        binding = self._channel.binding_for(embed.id)
        conversation = await self._resolver.resolve(binding, caller.user, embed.agent, context)
        self._channel.submit(binding, caller.account, body.text, images=images)
        return web.json_response({"id": conversation.id}, status=201)

    async def _read(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        conversation = self._visible(caller, embed, request)
        return web.json_response(await self._chat.read(conversation, self._channel.ready))

    async def _say(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        self._require_channel()
        binding = self._binding(embed, self._visible(caller, embed, request))
        body = await RequestBody.parse(request, MessageRequest, MAX_MESSAGE_BYTES)
        images = self._images(embed, body.images)
        self._channel.submit(binding, caller.account, body.text, images=images)
        return web.json_response({"ok": True}, status=202)

    async def _stop(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        self._require_channel()
        binding = self._binding(embed, self._visible(caller, embed, request))
        return web.json_response({"stopped": await self._channel.cancel(binding, caller.account)})

    async def _events(self, request: web.Request) -> web.StreamResponse:
        caller, embed = self._caller(request)
        return await self._chat.stream(request, self._visible(caller, embed, request))

    async def _image(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        conversation = self._visible(caller, embed, request)
        return await self._chat.image(conversation, request.match_info["image"])

    async def _voice(self, request: web.Request) -> web.Response:
        """Whether this caller gets the microphone here."""
        caller, embed = self._caller(request)
        available = (
            embed.allow_voice
            and caller.can(Permission.VOICE)
            and self._transcription is not None
            and self._transcription.available()
        )
        return web.json_response({"available": available})

    async def _transcribe(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        if not embed.allow_voice or self._transcription is None:
            raise web.HTTPForbidden(text="this chat takes no voice")
        if not caller.can(Permission.VOICE):
            raise web.HTTPForbidden(text="you may not use voice")
        return await self._transcription.respond(request)

    @staticmethod
    def _images(embed: Embed, uploads: list[ImageUpload]) -> list[InboundImage]:
        if uploads and not embed.allow_images:
            raise web.HTTPForbidden(text="this chat takes no images")
        return [u.inbound() for u in uploads]

    async def _file(self, request: web.Request) -> web.Response:
        """A picture or document an approval of this chat shows."""
        caller, embed = self._caller(request)
        approval = self._approvals.get(request.match_info["aid"])
        conversation = self._conversations.get(approval.conversation_id) if approval else None
        if (
            approval is None
            or conversation is None
            or not self._own(caller, embed, conversation, request)
        ):
            raise web.HTTPNotFound(text="no such approval")
        return await self._files.response(approval, request.query.get("ref", ""))

    async def _answer(self, request: web.Request) -> web.Response:
        caller, embed = self._caller(request)
        body = await RequestBody.parse(request, AnswerRequest)
        approval = self._approvals.get(request.match_info["aid"])
        conversation = self._conversations.get(approval.conversation_id) if approval else None
        if (
            approval is None
            or conversation is None
            or not self._own(caller, embed, conversation, request)
        ):
            raise web.HTTPNotFound(text="no such approval")
        if not await self._service.answer(approval.id, body.answer, caller.account):
            raise web.HTTPConflict(text="not pending any more, or you may not answer it")
        return web.json_response({"ok": True})

    def _caller(self, request: web.Request) -> tuple[WebCaller, Embed]:
        """The caller (`EmbedAuth` checked them against this embed) and the embed."""
        caller = WebAuth.caller(request)
        embed = self._access.find(request.match_info["id"])
        if embed is None:
            raise web.HTTPNotFound(text="no such embedded chat")
        return caller, embed

    def _visible(self, caller: WebCaller, embed: Embed, request: web.Request) -> Conversation:
        conversation = self._conversations.get(request.match_info["cid"])
        if conversation is None or not self._own(caller, embed, conversation, request):
            raise web.HTTPNotFound(text="no such conversation")
        return conversation

    @staticmethod
    def _visitor(embed: Embed, request: web.Request) -> str | None:
        """An anonymous visitor's token, which alone sees its conversations."""
        return request[CURRENT_TOKEN].id[:PUBLIC_ID] if embed.anonymous else None

    def _own(
        self,
        caller: WebCaller,
        embed: Embed,
        conversation: Conversation,
        request: web.Request,
    ) -> bool:
        if embed.anonymous:
            context = conversation.context
            if context is None or context.visitor != self._visitor(embed, request):
                return False
        return caller.user.id in conversation.participants and any(
            b.channel == self._channel.name and b.address == embed.id for b in conversation.bindings
        )

    def _binding(self, embed: Embed, conversation: Conversation) -> ChannelBinding:
        return next(
            b
            for b in conversation.bindings
            if b.channel == self._channel.name and b.address == embed.id
        )

    def _require_channel(self) -> None:
        if not self._channel.ready:
            raise web.HTTPServiceUnavailable(text="the embedded chat channel is not enabled")
