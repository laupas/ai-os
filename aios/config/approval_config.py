from pydantic import BaseModel, ConfigDict, Field


class ApprovalConfig(BaseModel):
    """How approvals are asked. Which tools ask is under `permissions`."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    timeout_seconds: int = 86400
    """An unanswered approval is treated as No after this long. The turn waits for it:
    time spent waiting does not count against `agent.turn_timeout_seconds`."""

    rule_days: int = Field(default=30, ge=0, le=365)
    """How long an "allow from now on" made on a chat channel lasts (0: no end). The
    console lets the approver choose."""
