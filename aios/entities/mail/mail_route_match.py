import re

from pydantic import BaseModel, field_validator


class MailRouteMatch(BaseModel):
    """Which mail a route takes: by the address it was sent to and its subject,
    never by what the mail says. Both given means both must match."""

    to: list[str] = []
    """Local parts at the inbound domain (`invoices` for invoices@…); empty: any."""
    subject: str | None = None
    """A regular expression searched in the subject."""

    @field_validator("to")
    @classmethod
    def _local_parts(cls, value: list[str]) -> list[str]:
        return [v.strip().lower().split("@", 1)[0] for v in value if v.strip()]

    @field_validator("subject")
    @classmethod
    def _valid_pattern(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                re.compile(value)
            except re.error as exc:
                raise ValueError(f"not a regular expression: {exc}") from exc
        return value
