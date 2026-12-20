import json
from datetime import UTC, datetime

from aios.channels.message_chunker import MessageChunker
from aios.channels.slack.markdown_to_mrkdwn import MarkdownToMrkdwn
from aios.channels.slack.slack_blocks import SlackBlocks
from aios.channels.slack.slack_event_reader import SlackEventReader
from aios.entities.approvals.approval import Approval
from aios.entities.conversations.channel_binding import ChannelBinding

BOT = "UBOT"


def _reader(known: set[str] | None = None) -> SlackEventReader:
    return SlackEventReader(BOT, lambda b: b.thread in (known or set()))


def _event(**overrides: object) -> dict[str, object]:
    event: dict[str, object] = {
        "type": "message",
        "user": "U1",
        "channel": "C1",
        "channel_type": "channel",
        "ts": "100.1",
        "text": "hello",
    }
    event.update(overrides)
    return event


def test_dm_is_always_read_and_starts_its_own_thread() -> None:
    message = _reader().read(_event(channel_type="im"))
    assert message is not None
    assert message.binding == ChannelBinding(channel="slack", address="C1", thread="100.1")
    assert message.sender.address == "U1"


def test_channel_message_needs_a_mention_and_loses_it() -> None:
    assert _reader().read(_event()) is None
    message = _reader().read(_event(text=f"<@{BOT}> what's up"))
    assert message is not None and message.text == "what's up"


def test_reply_in_a_known_thread_needs_no_mention() -> None:
    message = _reader({"99.0"}).read(_event(thread_ts="99.0"))
    assert message is not None and message.binding.thread == "99.0"


def test_bots_edits_and_empty_mentions_are_ignored() -> None:
    reader = _reader()
    assert reader.read(_event(channel_type="im", bot_id="B1")) is None
    assert reader.read(_event(channel_type="im", subtype="message_changed")) is None
    assert reader.read(_event(text=f"<@{BOT}>")) is None


def test_markdown_becomes_mrkdwn_but_code_is_untouched() -> None:
    converter = MarkdownToMrkdwn()
    text = "## Title\n**bold** and [site](https://x.ch)\n```\n**not bold**\n```"
    assert converter.convert(text) == (
        "*Title*\n*bold* and <https://x.ch|site>\n```\n**not bold**\n```"
    )


def test_tables_become_code_blocks() -> None:
    result = MarkdownToMrkdwn().convert("| a | bb |\n|---|---|\n| 1 | 2 |")
    assert result == "```\na  bb\n-  --\n1  2\n```"


def test_chunker_prefers_line_breaks() -> None:
    chunker = MessageChunker(size=10)
    assert chunker.split("aaaa\nbbbb\ncccc") == ["aaaa\nbbbb", "cccc"]
    assert chunker.split("x" * 25) == ["x" * 10, "x" * 10, "x" * 5]
    assert chunker.split("") == [""]


def test_approval_buttons_carry_id_and_answer() -> None:
    approval = Approval(
        id="a1",
        conversation_id="c",
        binding=ChannelBinding(channel="slack", address="C1", thread="1.0"),
        question="Send?",
        options=["Yes", "No"],
        created_at=datetime.now(UTC),
    )
    blocks = SlackBlocks()
    buttons = blocks.approval(approval)[1]["elements"]
    assert [blocks.read_approval_value(b["value"]) for b in buttons] == [
        ("a1", "Yes"),
        ("a1", "No"),
    ]


def test_binding_of_a_threaded_message_is_its_thread() -> None:
    binding = SlackBlocks.binding_of("C1", {"ts": "2.0", "thread_ts": "1.0"})
    assert binding.thread == "1.0"


def test_voice_note_without_text_is_kept_with_its_file() -> None:
    event = _event(
        channel_type="im",
        text="",
        subtype="file_share",
        files=[{"name": "audio_message.m4a", "mimetype": "audio/mp4", "url_private_download": "u"}],
    )
    message = _reader().read(event)
    assert message is not None and message.text == ""
    assert message.attachments[0].mime_type == "audio/mp4"


def test_voice_notes_recognises_audio() -> None:
    from aios.channels.slack.slack_voice_notes import SlackVoiceNotes
    from aios.transcription.openai_transcriber import OpenAiTranscriber
    from aios.transcription.transcription_settings import TranscriptionSettings
    from aios.users.voice_gate import VoiceGate
    from tests.fakes.world import World

    w = World()
    notes = SlackVoiceNotes(
        "xoxb", OpenAiTranscriber(TranscriptionSettings(None)), VoiceGate(w.users, w.authorizer)
    )
    message = _reader().read(
        _event(channel_type="im", text="", files=[{"name": "a.ogg", "mimetype": ""}])
    )
    assert message is not None and notes.audio_in(message) is not None


def test_an_image_from_a_phone_comes_as_slacks_thumbnail_and_a_png_as_it_is() -> None:
    files = [
        {
            "name": "IMG_1.heic",
            "mimetype": "image/heic",
            "url_private_download": "https://files.slack.com/orig.heic",
            "thumb_720": "https://files.slack.com/t720.jpg",
            "thumb_1024": "https://files.slack.com/t1024.jpg",
        },
        {
            "name": "shot.png",
            "mimetype": "image/png",
            "url_private_download": "https://files.slack.com/shot.png",
            "thumb_1024": "https://files.slack.com/shot-t.png",
        },
    ]
    message = _reader().read(_event(channel_type="im", text="", files=files))
    assert message is not None
    assert [a.url for a in message.attachments] == [
        "https://files.slack.com/t1024.jpg",
        "https://files.slack.com/shot.png",
    ]


async def test_the_bot_token_goes_only_to_slack() -> None:
    from aios.channels.slack.slack_file_auth import SlackFileAuth
    from aios.conversations.attachment import Attachment

    auth = SlackFileAuth("xoxb-1")
    slack = Attachment(name="a", mime_type="image/png", url="https://files.slack.com/a.png")
    other = Attachment(name="a", mime_type="image/png", url="https://evil.example/files.slack.com")
    assert await auth.headers(slack) == {"Authorization": "Bearer xoxb-1"}
    assert await auth.headers(other) == {}


async def test_a_voice_note_is_fetched_with_the_token_only_from_slack_and_within_a_limit() -> None:
    from aios.channels.slack.slack_voice_notes import SlackVoiceNotes
    from aios.channels.voice_note_download import VoiceNoteDownload
    from aios.conversations.inbound_message import InboundMessage
    from aios.users.voice_gate import VoiceGate
    from tests.fakes.world import World

    class Recording(VoiceNoteDownload):
        def __init__(self) -> None:
            super().__init__()
            self.calls: list[tuple[str, dict[str, str] | None]] = []

        async def fetch(self, url: str, headers: dict[str, str] | None = None) -> bytes:
            self.calls.append((url, headers))
            return b"audio"

    class Echo:
        def is_available(self) -> bool:
            return True

        async def transcribe(self, data: bytes, name: str, language: str | None = None) -> str:
            return "heard"

    w = World()
    download = Recording()
    notes = SlackVoiceNotes("xoxb", Echo(), VoiceGate(w.users, w.authorizer), download)  # type: ignore[arg-type]

    def note(url: str) -> InboundMessage:
        message = _reader().read(
            _event(
                channel_type="im",
                text="",
                files=[{"name": "a.ogg", "mimetype": "audio/ogg", "url_private_download": url}],
            )
        )
        assert message is not None
        return message

    _, transcript = await notes.transcribe(note("https://evil.example/files.slack.com/a.ogg"))
    assert transcript is None and download.calls == []
    _, transcript = await notes.transcribe(note("https://files.slack.com/a.ogg"))
    assert transcript == "heard"
    assert download.calls == [("https://files.slack.com/a.ogg", {"Authorization": "Bearer xoxb"})]


async def test_slack_down_at_start_is_waited_out_not_fatal() -> None:
    from aios.channels.slack.slack_channel import SlackChannel

    channel = SlackChannel("xoxb", "xapp", None, None, None, None)  # type: ignore[arg-type]
    channel.RETRY_SECONDS = (0,)  # type: ignore[misc]
    answers = [RuntimeError("down"), RuntimeError("still down"), {"user_id": "UBOT"}]

    async def auth_test():  # type: ignore[no-untyped-def]
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    channel._client.auth_test = auth_test  # type: ignore[method-assign]
    assert await channel._bot_user_id() == "UBOT" and answers == []


def test_allow_from_now_on_buttons_follow_what_the_approval_offers() -> None:
    from aios.entities.approvals.allow_scope import AllowScope
    from aios.entities.approvals.approval_call import ApprovalCall

    approval = Approval(
        id="a1",
        conversation_id="c",
        binding=ChannelBinding(channel="slack", address="C1", thread="1.0"),
        question="Send?",
        options=["Yes", "No"],
        requester_id="bob",
        call=ApprovalCall(tool_name="mcp__mail__send", tool_input={"to": "ann"}, agent="mail"),
        created_at=datetime.now(UTC),
    )
    blocks = SlackBlocks()
    buttons = blocks.approval(approval)[1]["elements"]
    assert [b["text"]["text"] for b in buttons] == [
        "Yes",
        "No",
        "Always allow this exact call",
        "Always allow for ann",
        "Always allow mail send for mail",
    ]
    assert len({b["action_id"] for b in buttons}) == len(buttons)
    assert [blocks.read_allow(b["value"]) for b in buttons] == [
        None,
        None,
        AllowScope.EXACT,
        AllowScope.PATTERN,
        AllowScope.TOOL,
    ]
    assert blocks.read_approval_value(buttons[4]["value"]) == ("a1", "Yes")
    plain = approval.model_copy(update={"call": None})
    assert len(blocks.approval(plain)[1]["elements"]) == 2


def test_a_batch_offers_approve_all_and_review_each() -> None:
    from aios.channels.slack.slack_blocks import BATCH_ACTION, REVIEW_ACTION
    from aios.entities.approvals.approval_batch import ApprovalBatch

    approval = Approval(
        id="a1",
        conversation_id="c",
        binding=ChannelBinding(channel="slack", address="C1", thread="1.0"),
        question="Send?",
        options=["Yes", "No"],
        created_at=datetime.now(UTC),
    )
    batch = ApprovalBatch(id="b1", approval_ids=["a1", "a2"], created_at=datetime.now(UTC))
    blocks = SlackBlocks()
    shown = blocks.batch(batch, [approval, approval.model_copy(update={"id": "a2"})])
    approve, review = shown[1]["elements"]
    assert (approve["action_id"], review["action_id"]) == (BATCH_ACTION, REVIEW_ACTION)
    assert approve["text"]["text"] == "Approve all (2)"
    assert blocks.read_batch(approve["value"]) == "b1"
    assert blocks.read_batch(json.dumps({"approval_id": "a1", "answer": "Yes"})) is None
