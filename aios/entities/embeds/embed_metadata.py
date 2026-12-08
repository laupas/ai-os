from typing import Any

from jsonschema import Draft202012Validator, SchemaError
from pydantic import BaseModel, model_validator


class EmbedMetadata(BaseModel):
    """What a conversation started in an embedded chat knows about where it is.

    `static` is set here by an administrator and trusted as configuration. `fields`
    is the JSON schema of what the page around the chat may add: as `ctx_<name>`
    in the frame's address, or posted to the frame by a script of the page. Only
    declared fields are kept, and the agent is told they are data from that page.
    """

    static: dict[str, str] = {}
    fields: dict[str, Any] = {"type": "object", "properties": {}}

    @model_validator(mode="after")
    def _check(self) -> "EmbedMetadata":
        if self.fields.get("type") != "object":
            raise ValueError('`metadata.fields` must be a JSON schema with "type": "object"')
        try:
            Draft202012Validator.check_schema(self.fields)
        except SchemaError as exc:
            raise ValueError(
                f"`metadata.fields` is not a valid JSON schema: {exc.message}"
            ) from exc
        return self
