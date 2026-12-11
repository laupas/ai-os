from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from aios.admission.admitted_turn import AdmittedTurn

if TYPE_CHECKING:
    from aios.admission.turn_admission import TurnAdmission


class TurnSlot:
    """The slot a running turn holds. While the turn only waits (for a human's
    approval, a workflow it started, a runner), `lend()` gives the slot to another
    turn and takes it back, ahead of new work, when the waiting ends. Parallel waits
    lend it once."""

    def __init__(self, admission: "TurnAdmission", turn: AdmittedTurn) -> None:
        self._admission = admission
        self.turn = turn
        self._lent = 0

    @asynccontextmanager
    async def lend(self) -> AsyncIterator[None]:
        self._lent += 1
        if self._lent == 1:
            await self._admission.release(self)
        try:
            yield
        finally:
            self._lent -= 1
            if self._lent == 0:
                await self._admission.take_back(self)
