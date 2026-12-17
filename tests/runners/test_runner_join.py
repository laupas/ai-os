from datetime import timedelta

from aios_runner.credential_opener import CredentialOpener

from aios.entities.runners.runner import Runner
from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tokens.api_tokens import ApiTokens
from aios.tokens.token_format import TokenFormat
from tests.fakes.fake_clock import FakeClock
from tests.runners.fake_link import FakeLink


async def _join() -> tuple[
    RunnerJoin, Collection[Runner], FakeClock, RunnerRegistry, Collection[ApiToken]
]:
    store = InMemoryDocumentStore()
    runners = Collection(CollectionDefinition(name="runners", entity=Runner), store)
    tokens = Collection(CollectionDefinition(name="api-tokens", entity=ApiToken), store)
    await runners.put(Runner(id="mac"))
    clock = FakeClock()
    registry = RunnerRegistry()
    join = RunnerJoin(runners, ApiTokens(tokens, clock), registry, clock)
    return join, runners, clock, registry, tokens


async def test_a_join_token_works_once_and_only_hashes_are_kept() -> None:
    join, runners, _, _, tokens = await _join()
    _, public = CredentialOpener.new_key()
    token = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
    assert TokenFormat.kind_of(token) is TokenKind.RUNNER_JOIN
    assert join.join_pending(runners.get("mac"))  # type: ignore[arg-type]

    joined = await join.redeem(token, public)

    assert joined is not None
    runner, secret = joined
    assert TokenFormat.kind_of(secret) is TokenKind.RUNNER
    assert runner.public_key == public
    stored = runners.get("mac")
    assert stored is not None and join.joined(stored) and not join.join_pending(stored)
    kept = "".join(t.model_dump_json() for t in tokens.all()) + stored.model_dump_json()
    assert secret not in kept and token not in kept
    assert await join.authenticate(secret) is not None
    assert await join.authenticate("aios_wrong") is None
    assert await join.authenticate(token) is None  # a join token never connects
    assert await join.redeem(token, public) is None


async def test_an_expired_token_or_a_bad_key_is_refused() -> None:
    join, runners, clock, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    token = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
    assert await join.redeem(token, "bm90IGEga2V5") is None
    clock.advance(RunnerJoin.VALID + timedelta(seconds=1))
    assert await join.redeem(token, public) is None


async def test_joining_again_shuts_out_the_old_computer() -> None:
    join, runners, _, registry, _ = await _join()
    _, public = CredentialOpener.new_key()
    first = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]
    assert first is not None
    old = FakeLink("mac").link
    registry.connect(old)

    second = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]

    assert second is not None
    assert await join.authenticate(first[1]) is None
    assert await join.authenticate(second[1]) is not None
    assert old.closed and registry.link("mac") is None


async def test_a_new_invitation_replaces_the_one_before() -> None:
    join, runners, _, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    first = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
    second = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
    assert await join.redeem(first, public) is None
    assert await join.redeem(second, public) is not None


async def test_a_switched_off_runner_cannot_connect() -> None:
    join, runners, _, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    joined = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]
    assert joined is not None
    await runners.put(joined[0].model_copy(update={"enabled": False}))
    assert await join.authenticate(joined[1]) is None


async def test_a_removed_runner_s_tokens_are_gone_for_a_new_one_of_that_name() -> None:
    join, runners, _, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    joined = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]
    assert joined is not None
    await runners.delete("mac")
    await join.forget("mac")
    await runners.put(Runner(id="mac"))
    assert await join.authenticate(joined[1]) is None
