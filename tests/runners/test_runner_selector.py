import pytest

from aios.entities.agents.agent import Agent
from aios.entities.runners.runner import Runner
from aios.entities.users.user import User
from aios.runners.no_runner_error import NoRunnerError
from aios.runners.runner_registry import RunnerRegistry
from aios.runners.runner_selector import RunnerSelector
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.users.audience import Audience
from tests.runners.fake_link import FakeLink

ALICE = User(id="alice", name="Alice")
BOB = User(id="bob", name="Bob")


class GroupAudience(Audience):
    """`everyone` includes everybody; `group:a` only Alice."""

    def includes(self, user: User | None, available_to: list[str] | None) -> bool:
        entries = available_to or []
        return "everyone" in entries or (user is ALICE and "group:a" in entries)


def _agent(*labels: str) -> Agent:
    return Agent(id="local", description="d", prompt="p", runs_on=list(labels))


async def _selector(*runners: Runner, online: tuple[str, ...] = ()) -> RunnerSelector:
    store = Collection(CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore())
    for runner in runners:
        await store.put(runner)
    registry = RunnerRegistry()
    for name in online:
        registry.connect(FakeLink(name).link)
    return RunnerSelector(store, registry, GroupAudience())


async def test_a_runner_needs_every_label() -> None:
    selector = await _selector(
        Runner(id="mac", labels=["mac"], available_to=["everyone"]),
        Runner(id="mini", labels=["mac", "home"], available_to=["everyone"]),
        online=("mac", "mini"),
    )
    runner, _ = selector.select(_agent("mac", "home"), ALICE)
    assert runner.id == "mini"
    runner, _ = selector.select(_agent("runner:mac"), ALICE)
    assert runner.id == "mac"


async def test_an_owned_runner_is_only_its_owners() -> None:
    selector = await _selector(Runner(id="mac", labels=["mac"], owner_id="alice"), online=("mac",))
    assert selector.select(_agent("mac"), ALICE)[0].id == "mac"
    with pytest.raises(NoRunnerError, match="set up for Bob"):
        selector.select(_agent("mac"), BOB)


async def test_a_shared_runner_follows_available_to_and_none_means_administrators() -> None:
    selector = await _selector(
        Runner(id="a", labels=["x"], available_to=["group:a"]),
        Runner(id="admins", labels=["y"]),
        online=("a", "admins"),
    )
    assert selector.select(_agent("x"), ALICE)[0].id == "a"
    with pytest.raises(NoRunnerError):
        selector.select(_agent("x"), BOB)
    with pytest.raises(NoRunnerError):
        selector.select(_agent("y"), ALICE)


async def test_a_runner_that_is_not_connected_or_full_is_an_error() -> None:
    selector = await _selector(
        Runner(id="mac", labels=["mac"], available_to=["everyone"], max_parallel=1)
    )
    with pytest.raises(NoRunnerError, match="none is connected"):
        selector.select(_agent("mac"), ALICE)

    full = await _selector(
        Runner(id="mac", labels=["mac"], available_to=["everyone"], max_parallel=1),
        online=("mac",),
    )
    _, link = full.select(_agent("mac"), ALICE)
    link.open_run("r1")
    with pytest.raises(NoRunnerError, match="busy"):
        full.select(_agent("mac"), ALICE)


async def test_a_switched_off_runner_is_not_used() -> None:
    selector = await _selector(
        Runner(id="mac", labels=["mac"], available_to=["everyone"], enabled=False),
        online=("mac",),
    )
    with pytest.raises(NoRunnerError):
        selector.select(_agent("mac"), ALICE)


async def test_a_turn_waits_for_a_busy_runner_and_reserves_its_place() -> None:
    import asyncio

    store = Collection(CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore())
    await store.put(Runner(id="mac", labels=["mac"], available_to=["everyone"], max_parallel=1))
    registry = RunnerRegistry()
    registry.connect(FakeLink("mac").link)
    selector = RunnerSelector(store, registry, GroupAudience(), wait_seconds=lambda: 30)
    selector.POLL_SECONDS = 0.01  # type: ignore[misc]
    _, link = await selector.acquire(_agent("mac"), ALICE, "r1")
    assert link.active == 1  # reserved before the run is opened
    told: list[str] = []

    async def on_wait(why: str) -> None:
        told.append(why)

    second = asyncio.create_task(selector.acquire(_agent("mac"), ALICE, "r2", on_wait))
    await asyncio.sleep(0.05)
    assert not second.done() and selector.waiting() == 1 and len(told) == 1
    link.release("r1")
    await asyncio.wait_for(second, 1)
    assert link.active == 1 and selector.waiting() == 0


async def test_a_busy_runner_is_given_up_on_after_the_wait() -> None:
    store = Collection(CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore())
    await store.put(Runner(id="mac", labels=["mac"], available_to=["everyone"], max_parallel=1))
    registry = RunnerRegistry()
    registry.connect(FakeLink("mac").link)
    selector = RunnerSelector(store, registry, GroupAudience(), wait_seconds=lambda: 0.05)
    selector.POLL_SECONDS = 0.01  # type: ignore[misc]
    await selector.acquire(_agent("mac"), ALICE, "r1")
    with pytest.raises(NoRunnerError, match="busy"):
        await selector.acquire(_agent("mac"), ALICE, "r2")
