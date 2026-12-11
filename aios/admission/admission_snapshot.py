from pydantic import BaseModel

from aios.admission.admitted_turn import AdmittedTurn


class AdmissionSnapshot(BaseModel):
    """The turns holding a slot and those waiting for one, in the order they will get it."""

    limit: int
    max_queued: int
    running: list[AdmittedTurn]
    lent: list[AdmittedTurn]
    """Admitted turns that gave their slot back while they wait (for an approval, a
    workflow, a runner); they take it back first when they go on."""
    waiting: list[AdmittedTurn]
