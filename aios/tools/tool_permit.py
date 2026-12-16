from pydantic import BaseModel


class ToolPermit(BaseModel):
    """One call `can_use_tool` allowed, as the tool server takes it."""

    agent: str | None = None
    """The agent that made the call, as the approval policy named it
    (`AgentTracker`), never as the call says."""
