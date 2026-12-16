from pydantic import BaseModel


class MemoryAutoApplyRequest(BaseModel):
    """The caller's own choice: may memory consolidation change their own memories
    without asking first (`User.memory_auto_apply`)."""

    auto_apply: bool
