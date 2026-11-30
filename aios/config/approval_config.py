from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator

from aios.entities.agents.tool_approval import ToolApproval


class ApprovalConfig(BaseModel):
    model_config = ConfigDict(use_attribute_docstrings=True)

    tools: dict[str, ToolApproval] = {}
    """Tool name (`mcp__<connector>__*` for all of a connector's) to `ask`, `allow`
    or `deny`, whichever agent calls it. An agent's own `approvals` override `ask`
    and `allow`, never `deny`. A tool left out is allowed, unless a code connector's
    manifest asks for it."""

    timeout_seconds: int = 86400
    """An unanswered approval is treated as No after this long. The turn waits for it:
    time spent waiting does not count against `agent.turn_timeout_seconds`."""

    @model_validator(mode="before")
    @classmethod
    def _from_lists(cls, data: Any) -> Any:
        """Reads the former `always` and `deny` lists into `tools`; a tool named in
        `tools` keeps its setting there."""
        if not isinstance(data, dict) or not ({"always", "deny"} & data.keys()):
            return data
        data = dict(data)
        tools: dict[str, Any] = {}
        tools |= {name: ToolApproval.ASK for name in data.pop("always", None) or []}
        tools |= {name: ToolApproval.DENY for name in data.pop("deny", None) or []}
        data["tools"] = tools | (data.get("tools") or {})
        return data
