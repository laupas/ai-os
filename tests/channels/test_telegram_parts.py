from aios.channels.telegram.markdown_to_telegram_html import MarkdownToTelegramHtml
from aios.channels.telegram.telegram_keyboards import TelegramKeyboards
from aios.channels.telegram.telegram_threads import TelegramThreads
from aios.channels.telegram.telegram_update_reader import FILE, TelegramUpdateReader
from aios.entities.approvals.approval import Approval
from aios.entities.conversations.channel_binding import ChannelBinding
from tests.fakes.fake_clock import FakeClock


def _reader(threads: TelegramThreads | None = None, known: set[str] | None = None):
    threads = threads or TelegramThreads()
    return TelegramUpdateReader(
        42, "aios_bot", threads, lambda b: b.thread in (known or set())
    ), threads


def _message(text: str = "hi", chat_type: str = "private", **extra) -> dict:
    chat_id = 7 if chat_type == "private" else -100
    return {
        "message_id": extra.pop("message_id", 1),
        "from": {"id": 7, "is_bot": False, "username": "alice"},
        "chat": {"id": chat_id, "type": chat_type},
        "text": text,
        **extra,
    }


def test_a_private_message_is_one_conversation_by_the_numeric_sender_id() -> None:
    reader, _ = _reader()
    message = reader.read(_message("Hello"))
    assert message is not None
    assert message.sender.address == "7"
    assert message.binding == ChannelBinding(channel="telegram", address="7", thread="chat")
    assert message.text == "Hello"


def test_new_starts_another_conversation_and_a_reply_goes_back() -> None:
    reader, threads = _reader()
    reader.read(_message("first", message_id=1))
    threads.restart("7", 5)
    assert reader.read(_message("second", message_id=6)).binding.thread == "chat-5"
    back = reader.read(
        _message("about the first", message_id=7, reply_to_message={"message_id": 1})
    )
    assert back.binding.thread == "chat"


def test_a_group_needs_a_mention_or_a_reply_in_a_conversation() -> None:
    reader, threads = _reader()
    assert reader.read(_message("chatter", "group")) is None
    started = reader.read(_message("@aios_bot what now?", "group", message_id=10))
    assert started.binding.thread == "m-10" and started.text == "what now?"
    threads.remember(started.binding, 11)  # the bot's answer
    reply = reader.read(
        _message("thanks", "group", message_id=12, reply_to_message={"message_id": 11})
    )
    assert reply.binding.thread == "m-10"
    to_bot = reader.read(
        _message(
            "hm", "group", message_id=13, reply_to_message={"message_id": 3, "from": {"id": 42}}
        )
    )
    assert to_bot is not None and to_bot.binding.thread == "m-13"


def test_a_forum_topic_is_one_conversation() -> None:
    reader, _ = _reader(known={"topic-5"})
    message = reader.read(
        _message("go on", "supergroup", is_topic_message=True, message_thread_id=5)
    )
    assert message.binding.thread == "topic-5"
    other, _ = _reader()
    assert (
        other.read(_message("x", "supergroup", is_topic_message=True, message_thread_id=6)) is None
    )


def test_bots_and_empty_messages_are_ignored_and_files_are_read() -> None:
    reader, _ = _reader()
    assert reader.read(_message("x", **{"from": {"id": 9, "is_bot": True}})) is None
    assert reader.read({**_message(""), "text": None}) is None
    message = reader.read(
        {
            **_message(""),
            "text": None,
            "caption": "look",
            "photo": [{"file_id": "small", "file_size": 10}, {"file_id": "big", "file_size": 99}],
            "voice": {"file_id": "v1", "mime_type": "audio/ogg"},
            "document": {"file_id": "d1", "file_name": "c.pdf", "mime_type": "application/pdf"},
        }
    )
    assert message.text == "look"
    assert [(a.name, a.url) for a in message.attachments] == [
        ("photo.jpg", FILE + "big"),
        ("voice.ogg", FILE + "v1"),
        ("c.pdf", FILE + "d1"),
    ]


def test_keyboards_round_trip_within_telegrams_limit() -> None:
    approval = Approval(
        id="a" * 16,
        conversation_id="c",
        binding=ChannelBinding(channel="telegram", address="7", thread="chat"),
        question="Go?",
        options=["Yes", "No"],
        created_at=FakeClock().now(),
    )
    keyboard = TelegramKeyboards.approval(approval)
    data = keyboard[1][0]["callback_data"]
    assert len(data.encode()) <= 64
    assert TelegramKeyboards.read(data) == ("a", "a" * 16, 1)
    assert TelegramKeyboards.read("s") == ("s", "", -1)
    assert TelegramKeyboards.read("a:x:y") is None and TelegramKeyboards.read("zzz") is None


def test_markdown_becomes_escaped_telegram_html() -> None:
    convert = MarkdownToTelegramHtml().convert
    assert (
        convert("**bold** and *it* and `a<b`")
        == "<b>bold</b> and <i>it</i> and <code>a&lt;b</code>"
    )
    assert convert("# Title\n<script>") == "<b>Title</b>\n&lt;script&gt;"
    assert (
        convert("[site](https://x.example/?a=1&b=2)")
        == '<a href="https://x.example/?a=1&amp;b=2">site</a>'
    )
    assert convert("```py\nif a < b: **x**\n```") == "<pre>if a &lt; b: **x**\n</pre>"
    assert convert("snake_case_name stays") == "snake_case_name stays"
