from typing import Any

from pydantic import BaseModel


class ApprovalCall(BaseModel):
    """The tool call an approval is about, kept only when the question may become a
    standing rule (`LiftableRule`): a question ai-os always asks carries none, so
    "allow from now on" is never offered for it."""

    tool_name: str
    tool_input: dict[str, Any]
    agent: str | None = None
    """The calling agent; None for a direct call (an MCP client's, a workflow step's)."""
