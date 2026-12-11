from typing import Any

from pydantic import BaseModel, ConfigDict, Field, SerializerFunctionWrapHandler, model_serializer


class MessageSpec(BaseModel):
    """A `send_message` step: as the tool of that name takes it. `to`, `text` and
    `subject` are templates."""

    model_config = ConfigDict(extra="forbid")

    to: str = Field(min_length=1)
    """A user's name or alias, or a team's name."""
    via: str = Field(min_length=1)
    """The channel to send on, e.g. `signal`, `slack`, `mail`."""
    text: str = Field(min_length=1)
    subject: str | None = None

    @model_serializer(mode="wrap")
    def _compact(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        return {k: v for k, v in data.items() if v is not None}
