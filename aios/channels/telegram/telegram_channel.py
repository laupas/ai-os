import asyncio
import html
import logging
from collections.abc import Callable
from typing import Any

from aios.approvals.allow_request import AllowRequest
from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.approval_presenter import ApprovalPresenter
from aios.approvals.batch_presenter import BatchPresenter
from aios.channels.authored_sender import AuthoredSender
from aios.channels.message_channel import MessageChannel
from aios.channels.message_chunker import MessageChunker
from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.channels.telegram.markdown_to_telegram_html import MarkdownToTelegramHtml
from aios.channels.telegram.telegram_api_error import TelegramApiError
from aios.channels.telegram.telegram_bot_api import TelegramBotApi
from aios.channels.telegram.telegram_files import TelegramFiles
from aios.channels.telegram.telegram_keyboards import APPROVAL, STOP, TelegramKeyboards
from aios.channels.telegram.telegram_status_tracker import TelegramStatusTracker
from aios.channels.telegram.telegram_threads import TelegramThreads
from aios.channels.telegram.telegram_update_reader import TelegramUpdateReader
from aios.channels.telegram.telegram_voice_notes import TelegramVoiceNotes
from aios.channels.thread_starter import ThreadStarter
from aios.config.icons_config import IconsConfig
from aios.conversations.artifact_presenter import ArtifactPresenter
from aios.conversations.inbound_handler import InboundHandler
from aios.conversations.inbound_message import InboundMessage
from aios.conversations.link_artifact_presenter import LinkArtifactPresenter
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.user import User
from aios.progress.progress_event import ProgressEvent
from aios.progress.progress_reporter import ProgressReporter

log = logging.getLogger(__name__)

NEW_COMMAND = "/new"
START_COMMAND = "/start"
NEW_STARTED = "Started a new conversation."
CANNOT_ANSWER = "You can't answer this one: it is no longer pending, or you may not approve it."
WELCOME = (
    "Hello. Your Telegram id is {id}. To talk with ai-os, an administrator adds it as a "
    "telegram account to your user under Settings → Users."
)


class TelegramChannel(
    MessageChannel,
    ProgressReporter,
    ApprovalPresenter,
    BatchPresenter,
    ThreadStarter,
    AuthoredSender,
    ArtifactPresenter,
):
    """Telegram through the Bot API, by long polling (`getUpdates`): ai-os asks
    Telegram for messages, so no public address is needed, like Slack's Socket
    Mode. A private chat is one conversation until `/new`; in a group, each
    message mentioning the bot is one (see `TelegramThreads`). Who may talk is
    decided by the gateway from the users' telegram accounts (numeric ids), not
    here; `/start` tells a person the id an administrator needs.

    Progress is one message edited in place with a Stop button; approvals are
    inline buttons, and a click answers only for someone the approval service
    accepts. A bot cannot post as a person, so another channel's words are
    labelled with their author."""

    RETRY_SECONDS = (5, 30, 60, 300, 900)

    def __init__(
        self,
        api: TelegramBotApi,
        converter: MarkdownToTelegramHtml,
        chunker: MessageChunker,
        voice_notes: TelegramVoiceNotes,
        files: TelegramFiles,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._api = api
        self._converter = converter
        self._chunker = chunker
        self._voice_notes = voice_notes
        self._files = files
        self._icons = icons
        self._threads = TelegramThreads()
        self._status = TelegramStatusTracker(api, self._threads)
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def name(self) -> str:
        return "telegram"

    async def start(self, inbound: InboundHandler, answers: ApprovalAnswerHandler) -> None:
        me = await self._me()
        reader = TelegramUpdateReader(
            int(me["id"]), str(me.get("username") or ""), self._threads, inbound.is_known
        )
        log.info("telegram connected as @%s", me.get("username"))
        offset: int | None = None
        failures = 0
        while True:
            try:
                updates = await self._api.get_updates(offset)
                failures = 0
            except asyncio.CancelledError:
                raise
            except TelegramApiError as exc:
                wait = self.RETRY_SECONDS[min(failures, len(self.RETRY_SECONDS) - 1)]
                failures += 1
                hint = (
                    " (another program polls this bot, or a webhook is set)"
                    if exc.code == 409
                    else ""
                )
                log.error("telegram: %s%s; again in %ss", exc, hint, wait)
                await asyncio.sleep(wait)
                continue
            for update in updates or []:
                offset = int(update["update_id"]) + 1
                self._spawn(self._dispatch(update, reader, inbound, answers))

    async def _me(self) -> dict[str, Any]:
        """Who the bot is. Until Telegram answers, keeps asking with longer waits
        rather than failing: a channel that ends stops ai-os."""
        failures = 0
        while True:
            try:
                return await self._api.get_me()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                wait = self.RETRY_SECONDS[min(failures, len(self.RETRY_SECONDS) - 1)]
                failures += 1
                log.error(
                    "telegram could not connect (%s); the other channels go on, again in %ss",
                    self._api.redact(str(exc)),
                    wait,
                )
                await asyncio.sleep(wait)

    async def _dispatch(
        self,
        update: dict[str, Any],
        reader: TelegramUpdateReader,
        inbound: InboundHandler,
        answers: ApprovalAnswerHandler,
    ) -> None:
        try:
            if "callback_query" in update:
                await self._on_button(update["callback_query"], inbound, answers)
                return
            message = update.get("message")
            if not message:
                return
            if await self._command(message):
                return
            read = reader.read(message)
            if read is not None:
                await self._receive(inbound, read)
        except Exception:
            log.exception("telegram update %s failed", update.get("update_id"))

    async def _command(self, message: dict[str, Any]) -> bool:
        """`/start` and `/new` in a private chat, handled here."""
        chat = message.get("chat") or {}
        text = str(message.get("text") or "").strip()
        if chat.get("type") != "private" or text not in (START_COMMAND, NEW_COMMAND):
            return False
        chat_id = str(chat["id"])
        if text == START_COMMAND:
            sender = (message.get("from") or {}).get("id")
            await self._api.send_message(chat_id, html.escape(WELCOME.format(id=sender)))
            return True
        binding = self._threads.restart(chat_id, int(message["message_id"]))
        await self.send(binding, NEW_STARTED)
        return True

    async def _receive(self, inbound: InboundHandler, message: InboundMessage) -> None:
        if self._voice_notes.audio_in(message) is not None:
            if not self._voice_notes.allowed(message):
                if not message.text and self._voice_notes.may_be_told(message):
                    await self.send(
                        message.binding,
                        Phrases.text(Phrase.NO_VOICE_RIGHT, self._voice_notes.language(message)),
                    )
            else:
                message = await self._listen(message)
        if TelegramFiles.wanted(message):
            message = await self._files.fetch(message)
        if message.text or message.images or message.files:
            await inbound.handle(message)

    async def _listen(self, message: InboundMessage) -> InboundMessage:
        try:
            message, transcript = await self._voice_notes.transcribe(message)
        except Exception as exc:
            log.warning("voice note failed: %s", self._api.redact(str(exc)))
            transcript = None
        if transcript:
            await self.send(message.binding, self._icons().mark("voice") + transcript)
        elif not message.text:
            await self.send(
                message.binding,
                Phrases.text(Phrase.NO_VOICE, self._voice_notes.language(message)),
            )
        return message

    async def _on_button(
        self, query: dict[str, Any], inbound: InboundHandler, answers: ApprovalAnswerHandler
    ) -> None:
        sender = ChannelAccount(
            channel="telegram", address=str((query.get("from") or {}).get("id"))
        )
        message = query.get("message") or {}
        chat = str((message.get("chat") or {}).get("id"))
        data = str(query.get("data") or "")
        allow = TelegramKeyboards.read_allow(data)
        if allow is not None:
            await self._on_allow(query, message, chat, sender, answers, *allow)
            return
        batch = TelegramKeyboards.read_batch(data)
        if batch is not None:
            await self._on_batch(query, message, chat, sender, answers, *batch)
            return
        read = TelegramKeyboards.read(data)
        if read is None:
            await self._api.answer_callback_query(str(query["id"]))
            return
        kind, approval_id, index = read
        if kind == STOP:
            binding = self._status.binding_of(chat, int(message.get("message_id") or 0))
            stopped = binding is not None and await inbound.cancel(binding, sender)
            await self._api.answer_callback_query(
                str(query["id"]), None if stopped else "Nothing to stop."
            )
            return
        assert kind == APPROVAL
        options = [
            b[0]["text"] for b in (message.get("reply_markup") or {}).get("inline_keyboard", [])
        ]
        answer = options[index] if 0 <= index < len(options) else ""
        if answer and await answers.answer(approval_id, answer, sender):
            await self._api.answer_callback_query(str(query["id"]))
            question = html.escape(str(message.get("text") or ""))
            await self._api.edit_message_text(
                chat, int(message["message_id"]), f"{question}\n→ <b>{html.escape(answer)}</b>", []
            )
        else:
            await self._api.answer_callback_query(str(query["id"]), CANNOT_ANSWER)

    async def _on_allow(
        self,
        query: dict[str, Any],
        message: dict[str, Any],
        chat: str,
        sender: ChannelAccount,
        answers: ApprovalAnswerHandler,
        approval_id: str,
        scope: AllowScope,
    ) -> None:
        data = str(query.get("data") or "")
        rows = (message.get("reply_markup") or {}).get("inline_keyboard", [])
        label = next((b[0]["text"] for b in rows if b and b[0].get("callback_data") == data), "")
        allow = AllowRequest(scope=scope)
        if await answers.answer(approval_id, "Yes", sender, allow=allow):
            await self._api.answer_callback_query(str(query["id"]))
            question = html.escape(str(message.get("text") or ""))
            shown = html.escape(label or "Yes, from now on")
            await self._api.edit_message_text(
                chat, int(message["message_id"]), f"{question}\n→ <b>{shown}</b>", []
            )
        else:
            await self._api.answer_callback_query(str(query["id"]), CANNOT_ANSWER)

    async def _on_batch(
        self,
        query: dict[str, Any],
        message: dict[str, Any],
        chat: str,
        sender: ChannelAccount,
        answers: ApprovalAnswerHandler,
        batch_id: str,
        approve: bool,
    ) -> None:
        if approve:
            outcome = await answers.approve_all(batch_id, sender)
            if outcome is None:
                await self._api.answer_callback_query(str(query["id"]), CANNOT_ANSWER)
                return
            said = outcome.text()
        else:
            said = "Review them one by one above."
        await self._api.answer_callback_query(str(query["id"]))
        question = html.escape(str(message.get("text") or ""))
        await self._api.edit_message_text(
            chat, int(message["message_id"]), f"{question}\n→ <b>{html.escape(said)}</b>", []
        )

    async def send(self, binding: ChannelBinding, text: str) -> None:
        for chunk in self._chunker.split(text):
            await self._post(binding, chunk)

    async def _post(
        self,
        binding: ChannelBinding,
        markdown: str,
        keyboard: list[list[dict[str, str]]] | None = None,
    ) -> int | None:
        """Sends one message (as HTML, or as plain text if Telegram cannot parse
        that) and remembers it, so a reply to it finds its conversation."""
        common: dict[str, Any] = {
            "reply_to": TelegramThreads.root(binding),
            "thread_id": TelegramThreads.topic_id(binding),
            "keyboard": keyboard,
        }
        try:
            sent = await self._api.send_message(
                binding.address, self._converter.convert(markdown), **common
            )
        except TelegramApiError as exc:
            if exc.code != 400:
                raise
            sent = await self._api.send_message(binding.address, markdown, html=False, **common)
        message_id = int(sent["message_id"])
        self._threads.remember(binding, message_id)
        return message_id

    async def send_as(self, binding: ChannelBinding, text: str, author: User, via: str) -> None:
        await self.send(binding, f"**{author.name} ({via}):** {text}")

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        """`address` is a user id: a bot's private chat with a person has the same id."""
        sent = await self._api.send_message(address, html.escape(text))
        binding = self._threads.restart(address, int(sent["message_id"]))
        self._threads.remember(binding, int(sent["message_id"]))
        return binding

    async def report(self, binding: ChannelBinding, event: ProgressEvent) -> None:
        await self._status.add(binding, event.label)

    async def finish(self, binding: ChannelBinding) -> None:
        await self._status.finish(binding)

    async def present(self, approval: Approval) -> None:
        await self._post(approval.binding, approval.question, TelegramKeyboards.approval(approval))

    async def present_batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> None:
        assert batch.binding is not None
        lines = "\n".join(f"• {a.question.splitlines()[0][:200]}" for a in approvals)
        await self._post(
            batch.binding,
            f"{len(approvals)} approvals waiting here\n{lines}",
            TelegramKeyboards.batch(batch, len(approvals)),
        )

    async def show_artifact(
        self, binding: ChannelBinding, artifact: Artifact, link: str | None
    ) -> None:
        try:
            await self._api.send_document(
                binding.address,
                artifact.file_name,
                artifact.data,
                caption=artifact.title,
                thread_id=TelegramThreads.topic_id(binding),
                reply_to=TelegramThreads.root(binding),
            )
        except TelegramApiError:
            log.warning("could not send artifact %s; linking it", artifact.id)
            await LinkArtifactPresenter(self).show_artifact(binding, artifact, link)

    def _spawn(self, coroutine: Any) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
