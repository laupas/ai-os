import asyncio

from aios.admission.admitting_agent_engine import AdmittingAgentEngine
from aios.admission.turn_admission import TurnAdmission
from aios.entities.runners.runner import Runner
from aios.progress.progress_event import ProgressEvent
from aios.runners.overflow_seat import OverflowSeat
from aios.runners.runner_registry import RunnerRegistry
from aios.runners.runner_selector import RunnerSelector
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from tests.admission.test_admitting_agent_engine import (
    _Agents,
    _HeldEngine,
    _request,
    _settle,
    _turn,
)
from tests.fakes.fake_clock import FakeClock
from tests.runners.fake_link import FakeLink
from tests.runners.test_runner_selector import ALICE, BOB, GroupAudience


async def _selector(*runners: Runner, online: tuple[str, ...] = ()) -> RunnerSelector:
    store = Collection(CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore())
    for runner in runners:
        await store.put(runner)
    registry = RunnerRegistry()
    for name in online:
        registry.connect(FakeLink(name).link)
    return RunnerSelector(store, registry, GroupAudience())


def _runner(name: str, overflow: bool = True, **fields) -> Runner:  # type: ignore[no-untyped-def]
    return Runner.model_validate(
        {"id": name, "overflow": overflow, "public_key": "k", "available_to": ["everyone"]} | fields
    )


async def _ignore(event: ProgressEvent) -> None:
    return None


async def test_only_a_connected_runner_that_takes_overflow_and_is_open_to_the_user() -> None:
    selector = await _selector(
        _runner("off", overflow=False),
        _runner("away"),
        _runner("alices", available_to=["group:a"]),
        _runner("full", max_parallel=1),
        online=("off", "alices", "full"),
    )
    assert selector.take_overflow(BOB) is not None  # full has room yet
    assert selector.take_overflow(BOB) is None  # now it has none; alices is not Bob's
    seat = selector.take_overflow(ALICE)
    assert isinstance(seat, OverflowSeat) and seat.runner_id == "alices"
    assert selector.takes_overflow("alices", ALICE) and not selector.takes_overflow("away", ALICE)


async def test_a_full_queue_overflows_at_once_and_a_waiting_turn_after_a_while() -> None:
    admission = TurnAdmission(lambda: 1, lambda: 0)
    taken: list[str] = []

    def escape() -> str | None:
        taken.append("asked")
        return "runner"

    async with admission.admit(_turn()):
        async with admission.admit(_turn(), None, escape, 60) as place:
            assert place == "runner" and taken == ["asked"]  # refused here: at once

    admission = TurnAdmission(lambda: 1, lambda: 5)
    async with admission.admit(_turn()):
        start = asyncio.get_running_loop().time()
        async with admission.admit(_turn(), None, escape, 0.05) as place:
            assert place == "runner"
            assert asyncio.get_running_loop().time() - start >= 0.05
        assert admission.snapshot().waiting == []


async def test_a_slot_that_frees_in_time_wins_over_overflow() -> None:
    admission = TurnAdmission(lambda: 1, lambda: 5)
    first = admission.admit(_turn())
    await first.__aenter__()

    async def later() -> None:
        await asyncio.sleep(0.02)
        await first.__aexit__(None, None, None)

    task = asyncio.create_task(later())
    async with admission.admit(_turn(), None, lambda: "runner", 5) as place:
        assert place != "runner"
    await task


async def test_a_turn_with_no_slot_runs_on_an_overflow_runner_in_the_sandbox() -> None:
    inner = _HeldEngine()
    inner.release.set()
    admission = TurnAdmission(lambda: 1, lambda: 5)
    selector = await _selector(_runner("mac"), online=("mac",))
    engine = AdmittingAgentEngine(
        inner,
        admission,
        _Agents(),  # type: ignore[arg-type]
        FakeClock(),
        selector,
        lambda: 0.01,
    )
    async with admission.admit(_turn()):
        result = await engine.run_turn(_request("c"), _ignore)
    assert result.text == "ok"
    [moved] = inner.requests
    assert moved.overflow_to == "mac" and moved.overflow_run and moved.slot is None
    link = selector.seat("mac")[1]  # type: ignore[index]
    assert link.active == 0  # released afterwards


async def test_the_next_turn_tries_the_runner_of_the_last_one_first() -> None:
    inner = _HeldEngine()
    inner.release.set()
    admission = TurnAdmission(lambda: 1, lambda: 5)
    selector = await _selector(_runner("mac"), _runner("mini"), online=("mac", "mini"))
    engine = AdmittingAgentEngine(
        inner,
        admission,
        _Agents(),  # type: ignore[arg-type]
        FakeClock(),
        selector,
        lambda: 5,
    )
    request = _request("c")
    request = request.model_copy(
        update={"conversation": request.conversation.model_copy(update={"last_host": "mini"})}
    )
    await engine.run_turn(request, _ignore)  # a slot here is free, yet mini comes first
    assert inner.requests[-1].overflow_to == "mini"

    selector._runners._items["mini"] = _runner("mini", overflow=False)  # type: ignore[attr-defined]
    await engine.run_turn(request, _ignore)  # no longer: here, at once
    assert inner.requests[-1].overflow_to is None and inner.requests[-1].slot is not None


async def test_a_busy_last_runner_is_waited_for_then_the_turn_takes_a_free_slot() -> None:
    inner = _HeldEngine()
    inner.release.set()
    admission = TurnAdmission(lambda: 1, lambda: 5)
    selector = await _selector(_runner("mini", max_parallel=1), online=("mini",))
    held = selector.take_overflow(ALICE)
    assert held is not None
    engine = AdmittingAgentEngine(
        inner,
        admission,
        _Agents(),  # type: ignore[arg-type]
        FakeClock(),
        selector,
        lambda: 0.05,
    )
    labels: list[str] = []

    async def note(event: ProgressEvent) -> None:
        labels.append(event.label)

    request = _request("c")
    request = request.model_copy(
        update={"conversation": request.conversation.model_copy(update={"last_host": "mini"})}
    )
    await engine.run_turn(request, note)
    assert labels == ["Waiting for the runner mini"]
    assert inner.requests[-1].overflow_to is None and inner.requests[-1].slot is not None
    await _settle()


async def test_an_overflowed_turn_gets_the_sandbox_without_folders_or_bash(tmp_path) -> None:
    from aios.entities.agents.agent import Agent
    from aios.entities.runners.host_access import HostAccess
    from aios.runners.credential_sealer import CredentialSealer
    from aios.runners.runner_placement import RunnerPlacement
    from aios.runners.skill_bundle import SkillBundle

    class _Main:
        def main(self, name: str | None) -> Agent:
            return Agent(id="orchestrator", description="d", prompt="p", builtin_tools=["Bash"])

    selector = await _selector(
        _runner("mac", max_host_access=HostAccess.FULL, read_roots=["/Users/x"]),
        online=("mac",),
    )
    seat = selector.take_overflow(ALICE)
    assert seat is not None
    placement = RunnerPlacement(
        _Main(),  # type: ignore[arg-type]
        selector,
        CredentialSealer(),
        SkillBundle(tmp_path),
    )
    request = _request("c").model_copy(
        update={"overflow_to": seat.runner_id, "overflow_run": seat.run_id}
    )
    async with placement.placed(request) as host:
        assert host is not None
        assert host.scope.access is HostAccess.SANDBOX
        assert host.scope.read_roots == [] and not host.scope.shell
    assert selector.seat("mac")[1].active == 1  # type: ignore[index]  # the overflow releases it
    seat.release()
