from typing import ClassVar

from pydantic import BaseModel


class ProgressEvent(BaseModel):
    """Something the agent started doing, worded for a human."""

    label: str
    tool_name: str

    WAITING: ClassVar[str] = "aios:waiting"
    STEERED: ClassVar[str] = "aios:steered"

    @classmethod
    def waiting(cls, label: str) -> "ProgressEvent":
        """The turn waits before it starts (for a slot, for a runner): nothing done yet."""
        return cls(label=label, tool_name=cls.WAITING)

    @classmethod
    def steered(cls, label: str) -> "ProgressEvent":
        """About a message the user sent during the turn ("Got it: …")."""
        return cls(label=label, tool_name=cls.STEERED)

    @property
    def is_waiting(self) -> bool:
        return self.tool_name == self.WAITING
