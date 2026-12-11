import asyncio
import bisect
import itertools
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from aios.admission.admission_full_error import AdmissionFullError
from aios.admission.admission_snapshot import AdmissionSnapshot
from aios.admission.admitted_turn import AdmittedTurn
from aios.admission.turn_priority import TurnPriority
from aios.admission.turn_slot import TurnSlot

WaitCallback = Callable[[int], Awaitable[None]]


class TurnAdmission:
    """How many turns run at once here: each one starts a Claude CLI, which takes
    memory and CPU. A turn beyond `limit()` waits for a slot, by priority and then
    in the order it came; beyond `max_queued()` waiting turns it is refused.

    Both limits are read on every decision, so a change in aios.yaml applies at
    once. Everything happens on the event loop, so the state needs no lock: a
    waiting turn wakes on each change and checks whether it is its turn.
    """

    def __init__(self, limit: Callable[[], int], max_queued: Callable[[], int]) -> None:
        self._limit = limit
        self._max_queued = max_queued
        self._running: list[TurnSlot] = []
        self._lent: list[TurnSlot] = []
        self._waiting: list[tuple[int, int, TurnSlot]] = []
        self._order = itertools.count()
        self._changed = asyncio.Event()

    @asynccontextmanager
    async def admit(
        self, turn: AdmittedTurn, on_wait: WaitCallback | None = None
    ) -> AsyncIterator[TurnSlot]:
        """Holds a slot for the block. `on_wait(ahead)` is called while the turn
        waits, each time the number of waiting turns ahead of it changes."""
        slot = TurnSlot(self, turn)
        await self._wait(slot, turn.priority, on_wait, refusable=True)
        try:
            yield slot
        finally:
            self._leave(slot)

    def is_full(self) -> bool:
        """A new turn would be refused."""
        return not self._room_now() and len(self._waiting) >= self._max_queued()

    def snapshot(self) -> AdmissionSnapshot:
        return AdmissionSnapshot(
            limit=self._limit(),
            max_queued=self._max_queued(),
            running=[s.turn for s in self._running],
            lent=[s.turn for s in self._lent],
            waiting=[entry[2].turn for entry in self._waiting],
        )

    async def release(self, slot: TurnSlot) -> None:
        """Gives a running turn's slot to the next one; see `TurnSlot.lend`."""
        if slot in self._running:
            self._running.remove(slot)
            self._lent.append(slot)
            self._notify()

    async def take_back(self, slot: TurnSlot) -> None:
        if slot in self._lent:
            await self._wait(slot, TurnPriority.RESUMING, None, refusable=False)

    async def _wait(
        self,
        slot: TurnSlot,
        priority: TurnPriority,
        on_wait: WaitCallback | None,
        refusable: bool,
    ) -> None:
        if refusable and self.is_full():
            raise AdmissionFullError(
                f"ai-os is busy: {len(self._running)} turns are running and "
                f"{len(self._waiting)} are waiting; try again shortly"
            )
        entry = (int(priority), next(self._order), slot)
        bisect.insort(self._waiting, entry, key=lambda e: (e[0], e[1]))
        reported: int | None = None
        try:
            while True:
                if self._waiting[0] is entry and len(self._running) < self._limit():
                    self._waiting.pop(0)
                    if slot in self._lent:
                        self._lent.remove(slot)
                    self._running.append(slot)
                    self._notify()
                    return
                ahead = self._waiting.index(entry)
                if on_wait is not None and ahead != reported:
                    reported = ahead
                    await on_wait(ahead)
                    continue  # things may have moved while it reported
                changed = self._changed
                await changed.wait()
        except BaseException:
            if entry in self._waiting:
                self._waiting.remove(entry)
                self._notify()
            raise

    def _leave(self, slot: TurnSlot) -> None:
        if slot in self._running:
            self._running.remove(slot)
        if slot in self._lent:
            self._lent.remove(slot)
        self._notify()

    def _room_now(self) -> bool:
        return not self._waiting and len(self._running) < self._limit()

    def _notify(self) -> None:
        """Wakes every waiting turn; the next change gets a fresh event."""
        self._changed.set()
        self._changed = asyncio.Event()
