from datetime import timedelta

from aios_runner.credential_opener import CredentialOpener

from aios.entities.runners.runner import Runner
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from tests.fakes.fake_clock import FakeClock
from tests.runners.fake_link import FakeLink


async def _join() -> tuple[RunnerJoin, Collection[Runner], FakeClock, RunnerRegistry]:
    runners = Collection(
        CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore()
    )
    await runners.put(Runner(id="mac"))
    clock = FakeClock()
    registry = RunnerRegistry()
    return RunnerJoin(runners, registry, clock), runners, clock, registry


async def test_a_join_token_works_once_and_only_hashes_are_kept() -> None:
    join, runners, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    token = await join.invite(runners.get("mac"))  # type: ignore[arg-type]

    joined = await join.redeem(token, public)

    assert joined is not None
    runner, secret = joined
    assert runner.public_key == public and runner.join_sha256 is None
    stored = runners.get("mac")
    assert stored is not None and secret not in stored.model_dump_json()
    assert token not in stored.model_dump_json()
    assert join.authenticate(secret) is not None
    assert join.authenticate("aios_wrong") is None
    assert await join.redeem(token, public) is None


async def test_an_expired_token_or_a_bad_key_is_refused() -> None:
    join, runners, clock, _ = await _join()
    _, public = CredentialOpener.new_key()
    token = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
    assert await join.redeem(token, "bm90IGEga2V5") is None
    clock.advance(RunnerJoin.VALID + timedelta(seconds=1))
    assert await join.redeem(token, public) is None


async def test_joining_again_shuts_out_the_old_computer() -> None:
    join, runners, _, registry = await _join()
    _, public = CredentialOpener.new_key()
    first = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]
    assert first is not None
    old = FakeLink("mac").link
    registry.connect(old)

    second = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]

    assert second is not None
    assert join.authenticate(first[1]) is None and join.authenticate(second[1]) is not None
    assert old.closed and registry.link("mac") is None


async def test_a_switched_off_runner_cannot_connect() -> None:
    join, runners, _, _ = await _join()
    _, public = CredentialOpener.new_key()
    joined = await join.redeem(await join.invite(runners.get("mac")), public)  # type: ignore[arg-type]
    assert joined is not None
    await runners.put(joined[0].model_copy(update={"enabled": False}))
    assert join.authenticate(joined[1]) is None
