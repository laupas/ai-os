from typing import ClassVar

from pydantic import BaseModel


class ProgressEvent(BaseModel):
    """Something the agent started doing, worded for a human."""

    label: str
    tool_name: str

    WAITING: ClassVar[str] = "aios:waiting"

    @classmethod
    def waiting(cls, label: str) -> "ProgressEvent":
        """The turn waits before it starts (for a slot, for a runner): nothing done yet."""
        return cls(label=label, tool_name=cls.WAITING)

    @property
    def is_waiting(self) -> bool:
        return self.tool_name == self.WAITING
