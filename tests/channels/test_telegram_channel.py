import asyncio
from typing import Any

from aios.channels.message_chunker import MessageChunker
from aios.channels.telegram.markdown_to_telegram_html import MarkdownToTelegramHtml
from aios.channels.telegram.telegram_channel import CANNOT_ANSWER, TelegramChannel
from aios.channels.telegram.telegram_files import TelegramFiles
from aios.channels.telegram.telegram_keyboards import TelegramKeyboards
from aios.channels.telegram.telegram_voice_notes import TelegramVoiceNotes
from aios.conversations.inbound_handler import InboundHandler
from aios.conversations.inbound_message import InboundMessage
from aios.entities.approvals.approval import Approval
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from aios.progress.progress_event import ProgressEvent
from aios.users.voice_gate import VoiceGate
from tests.fakes.fake_answers import FakeAnswers
from tests.fakes.fake_telegram_api import FakeTelegramApi
from tests.fakes.fake_transcriber import FakeTranscriber
from tests.fakes.world import World


class FakeInbound(InboundHandler):
    def __init__(self) -> None:
        self.handled: list[InboundMessage] = []
        self.cancelled: list[ChannelBinding] = []

    async def handle(self, message: InboundMessage) -> None:
        self.handled.append(message)

    async def cancel(self, binding: ChannelBinding, sender: ChannelAccount) -> bool:
        self.cancelled.append(binding)
        return True

    def is_known(self, binding: ChannelBinding) -> bool:
        return False


class FakeDownload:
    def __init__(self, api: FakeTelegramApi) -> None:
        self._api = api

    async def fetch(self, url: str, headers: dict[str, str] | None = None) -> bytes:
        return self._api.files[url.removeprefix("fake-file:")]


async def _channel(
    api: FakeTelegramApi | None = None, world: World | None = None, transcriber=None
) -> tuple[TelegramChannel, FakeTelegramApi]:
    api = api or FakeTelegramApi()
    w = world or await World().setup()
    channel = TelegramChannel(
        api=api,
        converter=MarkdownToTelegramHtml(),
        chunker=MessageChunker(size=3500),
        voice_notes=TelegramVoiceNotes(
            api,
            transcriber or FakeTranscriber(),
            VoiceGate(w.users, w.authorizer),
            FakeDownload(api),
        ),
        files=TelegramFiles(api, FakeDownload(api)),  # type: ignore[arg-type]
    )
    return channel, api


async def _run(channel: TelegramChannel, inbound, answers) -> asyncio.Task:
    task = asyncio.create_task(channel.start(inbound, answers))
    await asyncio.sleep(0.01)
    return task


async def _settle(channel: TelegramChannel) -> None:
    for _ in range(5):
        await asyncio.sleep(0.01)
        if channel._tasks:
            await asyncio.gather(*channel._tasks)


def _message(text: str, **extra: Any) -> dict[str, Any]:
    return {
        "message_id": extra.pop("message_id", 1),
        "from": {"id": 7, "is_bot": False},
        "chat": {"id": 7, "type": "private"},
        "text": text,
        **extra,
    }


async def test_a_message_reaches_the_gateway_and_an_answer_goes_back_as_html() -> None:
    channel, api = await _channel()
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    api.deliver(message=_message("Hello"))
    await _settle(channel)
    [message] = inbound.handled
    assert message.sender == ChannelAccount(channel="telegram", address="7")
    await channel.send(message.binding, "**Done** <ok>")
    sent = api.sent()[-1]
    assert sent["chat_id"] == "7" and sent["parse_mode"] == "HTML"
    assert sent["text"] == "<b>Done</b> &lt;ok&gt;"
    task.cancel()


async def test_text_telegram_cannot_parse_goes_out_plain() -> None:
    channel, api = await _channel(FakeTelegramApi(reject_html=True))
    await channel.send(ChannelBinding(channel="telegram", address="7", thread="chat"), "a *b")
    assert api.sent()[-1]["text"] == "a *b" and api.sent()[-1].get("parse_mode") is None


async def test_a_failing_poll_does_not_end_the_channel(monkeypatch) -> None:
    monkeypatch.setattr(TelegramChannel, "RETRY_SECONDS", (0.01,))
    channel, api = await _channel(FakeTelegramApi(fail_polls=2))
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    api.deliver(message=_message("still here"))
    for _ in range(50):
        await asyncio.sleep(0.01)
        if inbound.handled:
            break
    assert not task.done()
    assert [m.text for m in inbound.handled] == ["still here"]
    task.cancel()


async def test_start_tells_the_id_and_new_starts_a_conversation() -> None:
    channel, api = await _channel()
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    api.deliver(message=_message("/start"))
    api.deliver(message=_message("/new", message_id=5))
    api.deliver(message=_message("next", message_id=6))
    await _settle(channel)
    texts = [s["text"] for s in api.sent()]
    assert "Your Telegram id is 7" in texts[0]
    assert texts[1] == "Started a new conversation."
    assert [m.binding.thread for m in inbound.handled] == ["chat-5"]
    task.cancel()


async def test_progress_is_one_message_with_stop_and_stop_cancels_its_turn() -> None:
    channel, api = await _channel()
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    binding = ChannelBinding(channel="telegram", address="7", thread="chat")
    await channel.report(binding, ProgressEvent(tool_name="gcal", label="Looking at the calendar"))
    await channel.report(binding, ProgressEvent(tool_name="write", label="Writing"))
    status = api.sent()[-1]
    assert status["reply_markup"]["inline_keyboard"] == TelegramKeyboards.stop()
    assert len(api.sent("editMessageText")) == 1
    message_id = 1001
    api.deliver(
        callback_query={
            "id": "q1",
            "from": {"id": 7},
            "data": "s",
            "message": {"message_id": message_id, "chat": {"id": 7}},
        }
    )
    await _settle(channel)
    assert inbound.cancelled == [binding]
    await channel.finish(binding)
    assert api.sent("editMessageText")[-1]["reply_markup"] == {"inline_keyboard": []}
    task.cancel()


def _approval() -> Approval:
    from tests.fakes.fake_clock import FakeClock

    return Approval(
        id="b" * 16,
        conversation_id="c",
        binding=ChannelBinding(channel="telegram", address="7", thread="chat"),
        question="Send it?",
        options=["Yes", "No"],
        created_at=FakeClock().now(),
    )


async def test_an_approval_button_answers_for_the_clicker_and_shows_the_answer() -> None:
    channel, api = await _channel()
    answers = FakeAnswers()
    task = await _run(channel, FakeInbound(), answers)
    approval = _approval()
    await channel.present(approval)
    shown = api.sent()[-1]
    keyboard = shown["reply_markup"]["inline_keyboard"]
    api.deliver(
        callback_query={
            "id": "q1",
            "from": {"id": 7},
            "data": keyboard[0][0]["callback_data"],
            "message": {
                "message_id": 1001,
                "chat": {"id": 7},
                "text": "Send it?",
                "reply_markup": {"inline_keyboard": keyboard},
            },
        }
    )
    await _settle(channel)
    assert answers.answers == [("b" * 16, "Yes", ChannelAccount(channel="telegram", address="7"))]
    assert api.sent("editMessageText")[-1]["text"] == "Send it?\n→ <b>Yes</b>"
    task.cancel()


async def test_a_refused_click_is_told_and_changes_nothing() -> None:
    channel, api = await _channel()
    task = await _run(channel, FakeInbound(), FakeAnswers(accept=False))
    keyboard = TelegramKeyboards.approval(_approval())
    api.deliver(
        callback_query={
            "id": "q2",
            "from": {"id": 8},
            "data": keyboard[1][0]["callback_data"],
            "message": {
                "message_id": 5,
                "chat": {"id": 7},
                "reply_markup": {"inline_keyboard": keyboard},
            },
        }
    )
    await _settle(channel)
    assert api.sent("answerCallbackQuery")[-1]["text"] == CANNOT_ANSWER
    assert api.sent("editMessageText") == []
    task.cancel()


async def test_a_voice_note_needs_the_voice_permission_and_is_transcribed() -> None:
    world = await World().setup()
    await world.users.put(
        world.alice.model_copy(
            update={"accounts": [ChannelAccount(channel="telegram", address="7")]}
        )
    )
    transcriber = FakeTranscriber("buy milk")
    channel, api = await _channel(world=world, transcriber=transcriber)
    api.files["v1"] = b"OggS"
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    voice = {**_message(""), "text": None, "voice": {"file_id": "v1", "mime_type": "audio/ogg"}}
    api.deliver(message=voice)
    await _settle(channel)
    assert world.authorizer.has(world.users.get("alice"), Permission.VOICE)
    assert [m.text for m in inbound.handled] == ["buy milk"]
    assert transcriber.calls == [(b"OggS", "voice.ogg")]
    assert api.sent()[-1]["text"].endswith("buy milk")  # the transcript is shown back
    task.cancel()

    stranger, api2 = await _channel(transcriber=FakeTranscriber())
    inbound2 = FakeInbound()
    task2 = await _run(stranger, inbound2, FakeAnswers())
    api2.files["v1"] = b"OggS"
    api2.deliver(message=voice)
    await _settle(stranger)
    assert inbound2.handled == []  # nobody it may listen for
    task2.cancel()


async def test_pictures_and_pdfs_are_downloaded_for_the_agent() -> None:
    channel, api = await _channel()
    api.files.update({"p1": b"\x89PNG", "d1": b"%PDF-1.4"})
    inbound = FakeInbound()
    task = await _run(channel, inbound, FakeAnswers())
    api.deliver(
        message={
            **_message(""),
            "text": None,
            "caption": "see",
            "photo": [{"file_id": "p1", "file_size": 4}],
            "document": {"file_id": "d1", "file_name": "c.pdf", "mime_type": "application/pdf"},
        }
    )
    await _settle(channel)
    [message] = inbound.handled
    assert [i.data for i in message.images] == [b"\x89PNG"]
    assert [(f.name, f.data) for f in message.files] == [("c.pdf", b"%PDF-1.4")]
    task.cancel()


async def test_a_run_opens_a_private_conversation_and_artifacts_are_files() -> None:
    from aios.entities.artifacts.artifact import Artifact
    from aios.entities.artifacts.artifact_format import ArtifactFormat
    from tests.fakes.fake_clock import FakeClock

    channel, api = await _channel()
    binding = await channel.start_thread("7", "⏰ Morning <run>")
    assert binding.thread.startswith("chat-")
    assert api.sent()[-1]["text"] == "⏰ Morning &lt;run&gt;"
    artifact = Artifact(
        id="c" * 16,
        conversation_id="x",
        user_id="u",
        title="Report",
        format=ArtifactFormat.MARKDOWN,
        content="# R",
        created_at=FakeClock().now(),
    )
    await channel.show_artifact(binding, artifact, None)
    assert api.documents == [("7", "Report.md", b"# R")]


async def test_the_token_never_reaches_a_log_line() -> None:
    api = FakeTelegramApi()
    assert api.redact("https://api.telegram.org/bot123:SECRET/getMe") == (
        "https://api.telegram.org/bot<token>/getMe"
    )


async def test_allow_from_now_on_answers_yes_with_its_scope() -> None:
    from aios.entities.approvals.allow_scope import AllowScope
    from aios.entities.approvals.approval_call import ApprovalCall

    channel, api = await _channel()
    answers = FakeAnswers()
    task = await _run(channel, FakeInbound(), answers)
    approval = _approval().model_copy(
        update={
            "requester_id": "bob",
            "call": ApprovalCall(tool_name="mcp__mail__send", tool_input={}, agent="mail"),
        }
    )
    await channel.present(approval)
    keyboard = api.sent()[-1]["reply_markup"]["inline_keyboard"]
    api.deliver(
        callback_query={
            "id": "q1",
            "from": {"id": 7},
            "data": keyboard[-1][0]["callback_data"],
            "message": {
                "message_id": 1001,
                "chat": {"id": 7},
                "text": "Send it?",
                "reply_markup": {"inline_keyboard": keyboard},
            },
        }
    )
    await _settle(channel)
    assert answers.answers == [("b" * 16, "Yes", ChannelAccount(channel="telegram", address="7"))]
    allow = answers.allowed[0]
    assert allow is not None and allow.scope is AllowScope.TOOL
    assert api.sent("editMessageText")[-1]["text"] == (
        "Send it?\n→ <b>Always allow mail send for mail</b>"
    )
    task.cancel()


async def test_approve_all_answers_the_batch_and_says_what_it_did() -> None:
    from aios.entities.approvals.approval_batch import ApprovalBatch

    channel, api = await _channel()
    answers = FakeAnswers()
    task = await _run(channel, FakeInbound(), answers)
    approval = _approval()
    batch = ApprovalBatch(
        id="c" * 16,
        binding=approval.binding,
        approval_ids=["x", "y"],
        created_at=approval.created_at,
    )
    await channel.present_batch(batch, [approval, approval])
    keyboard = api.sent()[-1]["reply_markup"]["inline_keyboard"]
    api.deliver(
        callback_query={
            "id": "q3",
            "from": {"id": 7},
            "data": keyboard[0][0]["callback_data"],
            "message": {"message_id": 1002, "chat": {"id": 7}, "text": "2 approvals waiting"},
        }
    )
    await _settle(channel)
    assert answers.batches == [("c" * 16, ChannelAccount(channel="telegram", address="7"))]
    assert api.sent("editMessageText")[-1]["text"].endswith("→ <b>Approved 2</b>")
    task.cancel()
