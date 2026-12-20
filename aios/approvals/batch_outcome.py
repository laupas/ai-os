from pydantic import BaseModel


class BatchOutcome(BaseModel):
    """What an "approve all" did."""

    approved: int = 0
    left_for_review: int = 0
    """What is never part of it (`Batchable`): reviewed one by one."""
    skipped: int = 0
    """No longer pending, or not the clicker's to answer."""
    approved_ids: list[str] = []
    """Which it approved, so a console marks only those answered."""

    def text(self) -> str:
        parts = [f"Approved {self.approved}"]
        if self.left_for_review:
            parts.append(f"{self.left_for_review} left to review one by one")
        if self.skipped:
            parts.append(f"{self.skipped} no longer yours to answer")
        return "; ".join(parts)
