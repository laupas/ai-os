from typing import Any

from pydantic import BaseModel


class ConversationContext(BaseModel):
    """Where a conversation was started, as the place told: an embedded chat's
    name, the values its configuration sets (`settings`, trusted) and those the
    page around it gave (`page`, data from another site, never instructions)."""

    source: str
    settings: dict[str, str] = {}
    page: dict[str, Any] = {}
    visitor: str | None = None
    """An anonymous visitor's session (its public id): only that frame sees the
    conversation, and no memories go into its prompt, since every visitor is the
    same guest user."""
