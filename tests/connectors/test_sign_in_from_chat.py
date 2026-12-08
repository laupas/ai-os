"""A connector sign-in asked for in a chat: an expired sign-in counts as none, the
agent hands out a link to sign in, and the conversation goes on once it is done."""

from datetime import UTC, datetime, timedelta

from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.sign_in_links import SignInLinks
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.engine.system_prompt_builder import SystemPromptBuilder
from aios.engine.turn_request import TurnRequest
from aios.entities.connectors.sign_in_mode import SignInMode
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.entities.memories.memory import Memory
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from tests.connectors.test_connector_sign_in import REDIRECT, _code_for, _world
from tests.connectors.test_per_user_sign_in import BOB, _collection, _token
from tests.connectors.test_per_user_sign_in import _world as _per_user_world
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_engine import FakeEngine
from tests.fakes.world import World

BINDING = ChannelBinding(channel="fake", address="room", thread="t1")


def _request(conversation_id: str = "c-1") -> TurnRequest:
    now = datetime.now(UTC)
    return TurnRequest(
        conversation=Conversation(id=conversation_id, created_at=now, updated_at=now),
        user=BOB,
        binding=ChannelBinding(channel="web", address="a", thread="t"),
        text="mails?",
    )


async def test_an_expired_sign_in_is_left_out_and_the_agent_gets_a_link(tmp_path) -> None:
    w, _ = await _per_user_world(tmp_path, sign_in=SignInMode.PER_USER)
    clock = FakeClock()
    tokens = ConnectorTokens(
        _collection(InMemoryDocumentStore()), SecretBox("a test key, long enough for one"), clock
    )
    w.connectors._tokens = tokens
    token = _token("gmail", "bob", "bobs")
    await tokens.put(token.model_copy(update={"expires_at": clock.now() + timedelta(minutes=5)}))
    assert "gmail" in w.connectors.servers(BOB)
    clock.advance(timedelta(minutes=6))  # renewing failed until it ran out
    stored = tokens.of_user("gmail", "bob")
    assert stored is not None and tokens.expired(stored)
    assert "gmail" not in w.connectors.servers(BOB)
    assert w.connectors.unavailable_for(BOB) == ["gmail"]

    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), InMemoryDocumentStore()
    )
    prompts = SystemPromptBuilder(
        w.agents,
        FakeClock(),
        lambda: "Europe/Zurich",
        MemoryPromptSection(memories),
        w.connectors,
        links=SignInLinks("https://aios.example.com/"),
    )
    prompt = prompts.build(_request("c 1"))
    assert "- gmail: https://aios.example.com/#/sign-in/gmail/c%201" in prompt
    assert "goes on by itself" in prompt
    # Without a public address there is no link to give: the Connectors page it is.
    plain = SystemPromptBuilder(
        w.agents, FakeClock(), lambda: "Europe/Zurich", MemoryPromptSection(memories), w.connectors
    ).build(_request())
    assert "#/sign-in/" not in plain and "under Connectors" in plain


async def test_the_sign_in_hands_back_the_conversation_that_asked(tmp_path) -> None:
    oauth, _, _, _, authorizer = await _world(tmp_path)
    try:
        url = await authorizer.start("homey", "alice", REDIRECT, conversation_id="c-7")
        state, code = _code_for(oauth, url)
        done = await authorizer.finish(state, code, None)
        assert (done.connector, done.user_id, done.conversation_id) == ("homey", "alice", "c-7")
    finally:
        await oauth.server.close()


async def test_the_conversation_goes_on_only_for_someone_who_takes_part() -> None:
    engine = FakeEngine(reply="the budget is 0")
    world = await World(engine=engine).setup()
    conversation = await world.resolver.resolve(BINDING, world.alice)
    note = "(ai-os: I have just signed in to maconomy.)"

    assert not await world.gateway.continue_conversation(conversation.id, "bob", note)
    assert not await world.gateway.continue_conversation("nope", "alice", note)
    assert engine.requests == []

    assert await world.gateway.continue_conversation(conversation.id, "alice", note)
    assert [r.text for r in engine.requests] == [note]
    assert world.channel.texts() == ["the budget is 0"]  # the note is not mirrored
    history = await world.recorder.history(conversation.id)
    assert [(m.role, m.text) for m in history] == [
        (MessageRole.USER, note),
        (MessageRole.ASSISTANT, "the budget is 0"),
    ]
