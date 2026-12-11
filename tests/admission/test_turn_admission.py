import asyncio
from datetime import UTC, datetime

import pytest

from aios.admission.admission_full_error import AdmissionFullError
from aios.admission.admitted_turn import AdmittedTurn
from aios.admission.turn_admission import TurnAdmission
from aios.admission.turn_priority import TurnPriority


def _turn(name: str, priority: TurnPriority = TurnPriority.INTERACTIVE) -> AdmittedTurn:
    return AdmittedTurn(
        conversation_id=name,
        user_id="u",
        user_name="User",
        agent="orchestrator",
        priority=priority,
        since=datetime(2026, 12, 11, tzinfo=UTC),
    )


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


class _Runs:
    """Turns that hold their slot until released, recording the order they started."""

    def __init__(self, admission: TurnAdmission) -> None:
        self.admission = admission
        self.started: list[str] = []
        self.waits: dict[str, list[int]] = {}
        self._gates: dict[str, asyncio.Event] = {}

    def start(self, name: str, priority: TurnPriority = TurnPriority.INTERACTIVE) -> asyncio.Task:
        gate = self._gates[name] = asyncio.Event()

        async def waiting(ahead: int) -> None:
            self.waits.setdefault(name, []).append(ahead)

        async def run() -> None:
            async with self.admission.admit(_turn(name, priority), waiting):
                self.started.append(name)
                await gate.wait()

        return asyncio.create_task(run())

    def finish(self, name: str) -> None:
        self._gates[name].set()


async def test_beyond_the_limit_turns_wait_and_start_in_order() -> None:
    runs = _Runs(TurnAdmission(lambda: 2, lambda: 10))
    tasks = [runs.start(n) for n in ("a", "b", "c", "d")]
    await _settle()
    assert runs.started == ["a", "b"]
    assert runs.waits == {"c": [0], "d": [1]}
    runs.finish("a")
    await _settle()
    assert runs.started == ["a", "b", "c"]
    assert runs.waits["d"] == [1, 0]
    for name in ("b", "c", "d"):
        runs.finish(name)
    await asyncio.gather(*tasks)
    assert runs.admission.snapshot().running == []


async def test_chats_go_before_triggers_and_workflow_steps() -> None:
    runs = _Runs(TurnAdmission(lambda: 1, lambda: 10))
    tasks = [runs.start("busy")]
    await _settle()
    tasks.append(runs.start("trigger", TurnPriority.TRIGGER))
    tasks.append(runs.start("step", TurnPriority.WORKFLOW))
    tasks.append(runs.start("chat"))
    await _settle()
    for name in ("busy", "chat", "step", "trigger"):
        runs.finish(name)
        await _settle()
    await asyncio.gather(*tasks)
    assert runs.started == ["busy", "chat", "step", "trigger"]


async def test_a_full_queue_refuses_a_new_turn() -> None:
    admission = TurnAdmission(lambda: 1, lambda: 1)
    runs = _Runs(admission)
    tasks = [runs.start("a"), runs.start("b")]
    await _settle()
    assert admission.is_full()
    with pytest.raises(AdmissionFullError):
        async with admission.admit(_turn("c")):
            pass
    runs.finish("a")
    runs.finish("b")
    await asyncio.gather(*tasks)
    assert not admission.is_full()


async def test_a_turn_stopped_while_waiting_leaves_the_queue() -> None:
    runs = _Runs(TurnAdmission(lambda: 1, lambda: 10))
    first = runs.start("a")
    waiting = runs.start("b")
    third = runs.start("c")
    await _settle()
    waiting.cancel()
    await _settle()
    assert [t.conversation_id for t in runs.admission.snapshot().waiting] == ["c"]
    runs.finish("a")
    runs.finish("c")
    await asyncio.gather(first, third)
    assert runs.started == ["a", "c"]


async def test_a_lent_slot_runs_another_turn_and_comes_back_first() -> None:
    admission = TurnAdmission(lambda: 1, lambda: 10)
    order: list[str] = []
    approved = asyncio.Event()

    async def asks_for_approval() -> None:
        async with admission.admit(_turn("asker")) as slot:
            order.append("asker starts")
            async with slot.lend():
                await approved.wait()
            order.append("asker goes on")

    async def other(name: str) -> None:
        async with admission.admit(_turn(name)):
            order.append(name)
            await _settle()

    asker = asyncio.create_task(asks_for_approval())
    await _settle()
    assert [t.conversation_id for t in admission.snapshot().lent] == ["asker"]
    await other("meanwhile")
    late = asyncio.create_task(other("late"))  # queued behind nobody, starts at once
    await late
    blocker_done = asyncio.Event()

    async def blocker() -> None:
        async with admission.admit(_turn("blocker")):
            await blocker_done.wait()

    held = asyncio.create_task(blocker())
    await _settle()
    queued = asyncio.create_task(other("queued"))
    await _settle()
    approved.set()
    await _settle()
    blocker_done.set()
    await asyncio.gather(asker, held, queued)
    assert order == ["asker starts", "meanwhile", "late", "asker goes on", "queued"]
