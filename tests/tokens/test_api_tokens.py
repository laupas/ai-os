from datetime import timedelta

from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tokens.api_tokens import ApiTokens
from tests.fakes.fake_clock import FakeClock


def _tokens() -> tuple[ApiTokens, Collection[ApiToken], FakeClock]:
    store = Collection(
        CollectionDefinition(name="api-tokens", entity=ApiToken), InMemoryDocumentStore()
    )
    clock = FakeClock()
    return ApiTokens(store, clock), store, clock


async def test_a_token_is_read_for_its_own_kind_only_and_kept_as_a_hash() -> None:
    tokens, store, _ = _tokens()
    entity, token = await tokens.issue(TokenKind.MCP, user_id="bob", name="laptop")
    assert tokens.read(token, TokenKind.MCP) == entity
    assert tokens.read(token, TokenKind.EMBED) is None
    assert tokens.read(None, TokenKind.MCP) is None
    assert all(token not in t.model_dump_json() for t in store.all())


async def test_a_token_ends_when_it_expires_or_sits_unused() -> None:
    tokens, _, clock = _tokens()
    _, short = await tokens.issue(TokenKind.MCP, lifetime=timedelta(days=1))
    idle_entity, idle = await tokens.issue(TokenKind.EMBED, idle_minutes=30)
    clock.advance(timedelta(minutes=20))
    await tokens.touch(idle_entity)
    clock.advance(timedelta(minutes=20))
    assert tokens.read(idle, TokenKind.EMBED) is not None  # used 20 minutes ago
    clock.advance(timedelta(minutes=31))
    assert tokens.read(idle, TokenKind.EMBED) is None
    clock.advance(timedelta(days=1))
    assert tokens.read(short, TokenKind.MCP) is None


async def test_a_token_without_an_end_lives_until_revoked() -> None:
    tokens, _, clock = _tokens()
    entity, token = await tokens.issue(TokenKind.TRIGGER, subject="nightly")
    clock.advance(timedelta(days=3650))
    assert tokens.read(token, TokenKind.TRIGGER) is not None
    await tokens.revoke(entity.id)
    assert tokens.read(token, TokenKind.TRIGGER) is None


async def test_ending_by_subject_by_user_or_by_the_token_itself() -> None:
    tokens, _, _ = _tokens()
    _, a = await tokens.issue(TokenKind.TRIGGER, subject="a")
    _, b = await tokens.issue(TokenKind.TRIGGER, subject="b")
    _, mine = await tokens.issue(TokenKind.MCP, user_id="bob")
    _, frame = await tokens.issue(TokenKind.EMBED, user_id="bob", subject="qms")
    assert await tokens.revoke_subject(TokenKind.TRIGGER, "a") == 1
    assert tokens.read(a, TokenKind.TRIGGER) is None
    assert tokens.read(b, TokenKind.TRIGGER) is not None
    await tokens.end(frame)
    assert tokens.read(frame, TokenKind.EMBED) is None
    assert await tokens.revoke_where(lambda t: t.user_id == "bob") == 1
    assert tokens.read(mine, TokenKind.MCP) is None


async def test_a_user_sees_and_ends_only_their_own_by_public_id() -> None:
    tokens, _, _ = _tokens()
    bobs, _ = await tokens.issue(TokenKind.MCP, user_id="bob")
    alices, _ = await tokens.issue(TokenKind.MCP, user_id="alice")
    assert [t.id for t in tokens.of_user("bob")] == [bobs.id]
    assert ApiTokens.public_id(bobs) != bobs.id
    assert not await tokens.end_one(ApiTokens.public_id(alices), "bob")
    assert await tokens.end_one(ApiTokens.public_id(bobs), "bob")
    assert tokens.of_user("bob") == []


async def test_only_the_newest_visitors_are_kept() -> None:
    tokens, store, _ = _tokens()
    made = [(await tokens.issue(TokenKind.EMBED, subject="qms", mode="guest"))[1] for _ in range(3)]
    await tokens.issue(TokenKind.EMBED, subject="other", mode="guest")
    await tokens.keep_newest(TokenKind.EMBED, "qms", "guest", 2)
    assert tokens.read(made[0], TokenKind.EMBED) is None
    assert all(tokens.read(t, TokenKind.EMBED) is not None for t in made[1:])
    assert len(store.all()) == 3
