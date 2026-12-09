from aios.channels.channel_capability import ChannelCapability
from aios.channels.teams.teams_channel_type import (
    APP_ID,
    CHAT_THREADS,
    PASSWORD,
    TENANT,
    TeamsChannelType,
)
from aios.channels.teams.teams_sender import TeamsSender
from aios.channels.thread_starter import ThreadStarter
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount

ACCOUNT = ChannelAccount(channel="teams", address="user-oid")
VALUES: dict[str, str | None] = {APP_ID: "bot", PASSWORD: "secret", TENANT: "t", CHAT_THREADS: None}


class FakeStarter(ThreadStarter):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.posts: list[tuple[str, str]] = []

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        if self.fail:
            raise RuntimeError("Forbidden: the app is not installed for the user")
        self.posts.append((address, text))
        return ChannelBinding(channel="teams", address="a:chat", thread="chat-1")


async def test_a_message_opens_a_thread_and_hands_back_its_binding() -> None:
    starter = FakeStarter()
    result = await TeamsSender(lambda: starter).send(ACCOUNT, "Lunch at 12?", "Today")
    assert starter.posts == [("user-oid", "**Today**\n\nLunch at 12?")]
    assert result.ok
    assert result.binding == ChannelBinding(channel="teams", address="a:chat", thread="chat-1")


async def test_a_failure_is_reported_not_raised() -> None:
    result = await TeamsSender(lambda: FakeStarter(fail=True)).send(ACCOUNT, "hi")
    assert not result.ok and "not installed" in result.detail
    assert result.binding is None


async def test_missing_values_are_said_when_sending() -> None:
    sender = TeamsChannelType(transcriber=None, voice_gate=None).create_sender(  # type: ignore[arg-type]
        {APP_ID: None, PASSWORD: None, TENANT: None, CHAT_THREADS: None}
    )
    result = await sender.send(ACCOUNT, "hi")
    assert not result.ok and "TEAMS_APP_ID" in result.detail


def test_teams_chats_and_sends_over_one_channel() -> None:
    channel_type = TeamsChannelType(transcriber=None, voice_gate=None)  # type: ignore[arg-type]
    assert channel_type.capabilities == {ChannelCapability.CHAT, ChannelCapability.SEND}
    sender = channel_type.create_sender(VALUES)
    channel = channel_type.create_channel(VALUES)
    assert isinstance(sender, TeamsSender)
    assert sender._starter() is channel
