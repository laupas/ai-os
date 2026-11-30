from enum import StrEnum


class ToolApproval(StrEnum):
    """Whether a tool call needs a human's yes first: globally in `approval.tools`,
    or for one agent in its `approvals`."""

    ASK = "ask"
    """Asked every time."""
    ALLOW = "allow"
    """Run without asking, including tools a code connector's manifest would ask for.
    The rules ai-os itself keeps (config changes, messages, webhooks, data access)
    still ask."""
    DENY = "deny"
    """Never run."""
