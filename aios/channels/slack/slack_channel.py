import asyncio
import logging
import re
from collections.abc import Callable
from typing import Any

from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from slack_bolt.async_app import AsyncApp
from slack_sdk.web.async_client import AsyncWebClient

from aios.approvals.allow_request import AllowRequest
from aios.approvals.approval_answer_handler import ApprovalAnswerHandler
from aios.approvals.approval_presenter import ApprovalPresenter
from aios.approvals.batch_presenter import BatchPresenter
from aios.channels.authored_sender import AuthoredSender
from aios.channels.image_downloader import ImageDownloader
from aios.channels.message_channel import MessageChannel
from aios.channels.message_chunker import MessageChunker
from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.channels.slack.markdown_to_mrkdwn import MarkdownToMrkdwn
from aios.channels.slack.slack_blocks import (
    APPROVAL_ACTION_PREFIX,
    REVIEW_ACTION,
    STOP_ACTION,
    SlackBlocks,
)
from aios.channels.slack.slack_event_reader import SlackEventReader
from aios.channels.slack.slack_status_tracker import SlackStatusTracker
from aios.channels.slack.slack_voice_notes import SlackVoiceNotes
from aios.channels.thread_starter import ThreadStarter
from aios.config.icons_config import IconsConfig
from aios.conversations.artifact_presenter import ArtifactPresenter
from aios.conversations.inbound_handler import InboundHandler
from aios.conversations.inbound_message import InboundMessage
from aios.conversations.link_artifact_presenter import LinkArtifactPresenter
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.artifacts.artifact import Artifact
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.user import User
from aios.progress.progress_event import ProgressEvent
from aios.progress.progress_reporter import ProgressReporter

log = logging.getLogger(__name__)

CANNOT_ANSWER = "You can't answer this one: it is no longer pending, or you may not approve it."


class SlackChannel(
    MessageChannel,
    ProgressReporter,
    ApprovalPresenter,
    BatchPresenter,
    ThreadStarter,
    AuthoredSender,
    ArtifactPresenter,
):
    """Slack over Socket Mode: outbound connection only, no public URL needed.

    Each thread is a conversation. Who may talk is decided by the gateway from the
    users' Slack accounts, not here.

    A bot token can only post as the bot. With the `chat:write.customize` scope it
    may set a name and picture per message, which is how a user's words typed on
    another channel are shown as theirs; without it they are labelled instead.

    Artifacts are uploaded into the thread as files, which needs `files:write`;
    without it they are linked instead.
    """

    def __init__(
        self,
        bot_token: str | None,
        app_token: str | None,
        blocks: SlackBlocks,
        converter: MarkdownToMrkdwn,
        chunker: MessageChunker,
        voice_notes: SlackVoiceNotes,
        images: ImageDownloader | None = None,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        if not bot_token or not app_token:
            raise RuntimeError("Slack needs SLACK_BOT_TOKEN and SLACK_APP_TOKEN")
        self._app_token = app_token
        self._client = AsyncWebClient(token=bot_token)
        self._blocks = blocks
        self._converter = converter
        self._chunker = chunker
        self._voice_notes = voice_notes
        self._images = images
        self._icons = icons
        self._status = SlackStatusTracker(self._client, blocks)
        self._tasks: set[asyncio.Task[None]] = set()
        self._can_customize: bool | None = None
        self._avatars: dict[str, str | None] = {}

    @property
    def name(self) -> str:
        return "slack"

    RETRY_SECONDS = (30, 60, 300, 900)
    """How long to wait before asking Slack again who the bot is, after each failure."""

    async def start(self, inbound: InboundHandler, answers: ApprovalAnswerHandler) -> None:
        app = AsyncApp(client=self._client)
        bot_user_id = await self._bot_user_id()
        reader = SlackEventReader(bot_user_id, inbound.is_known)

        @app.event("message")
        async def on_message(event: dict[str, Any]) -> None:
            message = reader.read(event)
            if message is not None:
                self._spawn(self._receive(inbound, message))

        @app.action(re.compile(f"^{APPROVAL_ACTION_PREFIX}"))
        async def on_approval(ack: Any, body: dict[str, Any], action: dict[str, Any]) -> None:
            await ack()
            await self._answer(answers, body, action)

        @app.action(STOP_ACTION)
        async def on_stop(ack: Any, body: dict[str, Any]) -> None:
            await ack()
            binding = self._blocks.binding_of(body["channel"]["id"], body["message"])
            sender = ChannelAccount(channel="slack", address=body["user"]["id"])
            await inbound.cancel(binding, sender)

        log.info("slack connected as %s", bot_user_id)
        handler = AsyncSocketModeHandler(app, self._app_token)
        try:
            await handler.start_async()
        finally:
            # start_async only ends by cancellation; close the client's aiohttp session.
            await handler.close_async()

    async def _bot_user_id(self) -> str:
        """Who the bot is. Until Slack answers (it is down, or the token was revoked)
        this keeps asking, with longer waits, rather than failing: a channel that
        ends stops ai-os, the console and the other channels with it."""
        failures = 0
        while True:
            try:
                return str((await self._client.auth_test())["user_id"])
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                wait = self.RETRY_SECONDS[min(failures, len(self.RETRY_SECONDS) - 1)]
                failures += 1
                log.error(
                    "slack could not connect (%s); the other channels go on, trying again in %ss",
                    exc,
                    wait,
                )
                await asyncio.sleep(wait)

    async def send(self, binding: ChannelBinding, text: str) -> None:
        for chunk in self._chunker.split(self._converter.convert(text)):
            await self._client.chat_postMessage(
                channel=binding.address, thread_ts=binding.thread, text=chunk
            )

    async def send_as(self, binding: ChannelBinding, text: str, author: User, via: str) -> None:
        if not await self._customizable():
            await self.send(binding, f"*{author.name} ({via}):* {text}")
            return
        account = author.account_for(self.name)
        avatar = await self._avatar(account.address) if account else None
        for chunk in self._chunker.split(self._converter.convert(text)):
            await self._client.chat_postMessage(
                channel=binding.address,
                thread_ts=binding.thread,
                text=chunk,
                username=f"{author.name} ({via})",
                icon_url=avatar,
            )

    async def _customizable(self) -> bool:
        if self._can_customize is None:
            try:
                response = await self._client.auth_test()
                scopes = str(response.headers.get("x-oauth-scopes", "")).split(",")
                self._can_customize = "chat:write.customize" in {s.strip() for s in scopes}
            except Exception:
                log.exception("could not read the Slack token's scopes")
                return False
        return self._can_customize

    async def _avatar(self, slack_user_id: str) -> str | None:
        if slack_user_id not in self._avatars:
            try:
                profile = (await self._client.users_info(user=slack_user_id))["user"]["profile"]
                self._avatars[slack_user_id] = profile.get("image_72")
            except Exception:
                self._avatars[slack_user_id] = None  # users:read missing, or no such user
        return self._avatars[slack_user_id]

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        """`address` is a channel id, or a user id to post into the DM with them."""
        response = await self._client.chat_postMessage(channel=address, text=text)
        return ChannelBinding(
            channel=self.name, address=str(response["channel"]), thread=str(response["ts"])
        )

    async def report(self, binding: ChannelBinding, event: ProgressEvent) -> None:
        await self._status.add(binding, event.label)

    async def finish(self, binding: ChannelBinding) -> None:
        await self._status.finish(binding)

    async def present(self, approval: Approval) -> None:
        await self._client.chat_postMessage(
            channel=approval.binding.address,
            thread_ts=approval.binding.thread,
            text=approval.question,
            blocks=self._blocks.approval(approval),
        )

    async def present_batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> None:
        assert batch.binding is not None
        await self._client.chat_postMessage(
            channel=batch.binding.address,
            thread_ts=batch.binding.thread,
            text=f"{len(approvals)} approvals waiting here",
            blocks=self._blocks.batch(batch, approvals),
        )

    async def show_artifact(
        self, binding: ChannelBinding, artifact: Artifact, link: str | None
    ) -> None:
        try:
            await self._client.files_upload_v2(
                channel=binding.address,
                thread_ts=binding.thread,
                content=artifact.content if artifact.format.is_text else artifact.data,
                filename=artifact.file_name,
                title=artifact.title,
            )
        except Exception:
            log.warning("could not upload artifact %s; linking it", artifact.id, exc_info=True)
            await LinkArtifactPresenter(self).show_artifact(binding, artifact, link)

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
        if self._images is not None and self._images.images_in(message):
            message = await self._images.fetch(message)
        if message.text or message.images:
            await inbound.handle(message)

    async def _listen(self, message: InboundMessage) -> InboundMessage:
        """The message with its voice note's transcript, which is also shown back."""
        try:
            message, transcript = await self._voice_notes.transcribe(message)
        except Exception as exc:
            log.warning("voice note failed: %s", exc)
            transcript = None
        if transcript:
            await self.send(message.binding, self._icons().mark("voice") + transcript)
        elif not message.text:
            await self.send(
                message.binding,
                Phrases.text(Phrase.NO_VOICE, self._voice_notes.language(message)),
            )
        return message

    async def _answer(
        self, answers: ApprovalAnswerHandler, body: dict[str, Any], action: dict[str, Any]
    ) -> None:
        user_id, channel_id = body["user"]["id"], body["channel"]["id"]
        sender = ChannelAccount(channel="slack", address=user_id)
        batch_id = self._blocks.read_batch(action["value"])
        if batch_id is not None:
            await self._answer_batch(answers, body, action, batch_id, sender)
            return
        approval_id, answer = self._blocks.read_approval_value(action["value"])
        scope = self._blocks.read_allow(action["value"])
        allow = AllowRequest(scope=scope) if scope is not None else None
        accepted = await answers.answer(approval_id, answer, sender, allow=allow)
        if accepted and allow is not None:
            answer = str((action.get("text") or {}).get("text") or answer)
        if accepted:
            question = body["message"].get("text", "")
            shown = body["message"].get("blocks") or []
            await self._client.chat_update(
                channel=channel_id,
                ts=body["message"]["ts"],
                text=f"{question} → {answer}",
                blocks=self._blocks.answered_in(shown, answer, user_id)
                if shown
                else self._blocks.answered(question, answer, user_id),
            )
        else:
            await self._client.chat_postEphemeral(
                channel=channel_id, user=user_id, text=CANNOT_ANSWER
            )

    async def _answer_batch(
        self,
        answers: ApprovalAnswerHandler,
        body: dict[str, Any],
        action: dict[str, Any],
        batch_id: str,
        sender: ChannelAccount,
    ) -> None:
        channel_id, ts = body["channel"]["id"], body["message"]["ts"]
        if action.get("action_id") == REVIEW_ACTION:
            text = "Review them one by one above."
        else:
            outcome = await answers.approve_all(batch_id, sender)
            if outcome is None:
                await self._client.chat_postEphemeral(
                    channel=channel_id, user=sender.address, text=CANNOT_ANSWER
                )
                return
            text = f"→ *{outcome.text()}* (<@{sender.address}>)"
        await self._client.chat_update(
            channel=channel_id, ts=ts, text=text, blocks=self._blocks.note(text)
        )

    def _spawn(self, coroutine: Any) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
