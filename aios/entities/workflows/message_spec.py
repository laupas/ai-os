from typing import Any

from pydantic import BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer


class MessageSpec(BaseModel):
    """A `send_message` step: as the tool of that name takes it. `to`, `text` and
    `subject` are templates."""

    model_config = ConfigDict(extra="forbid")

    to: str = Field(min_length=1)
    """A user's name or alias, or a team's name."""
    via: str | None = None
    """The way to send on, e.g. `signal`, `mail`; None: the one each recipient chose
    (`Reach.messages`), else the first that reaches them."""
    text: str = Field(min_length=1)
    subject: str | None = None

    @model_serializer(mode="wrap")
    def _compact(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        return {k: v for k, v in data.items() if v is not None}
