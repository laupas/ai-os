from enum import StrEnum


class StepKind(StrEnum):
    """What a workflow step does. Each step has exactly one of these keys."""

    AGENT = "agent"
    """One turn of an agent, without a chat."""
    WEBHOOK = "webhook"
    """A post to a webhook destination."""
    SEND_MESSAGE = "send_message"
    """A message to a user or team on a channel."""
    APPROVE = "approve"
    """A question to the user, waited for."""
    IF = "if"
    """`then` or `else`, by a condition."""
    FOREACH = "foreach"
    """`do` once per item of a list."""
    WORKFLOW = "workflow"
    """Another workflow, waited for."""
