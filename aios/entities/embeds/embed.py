import re

from pydantic import BaseModel, Field, field_validator

from aios.entities.embeds.embed_metadata import EmbedMetadata
from aios.entities.users.audience_entry import AudienceEntry

LABEL = r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
ORIGIN = re.compile(rf"^https://(\*\.)?{LABEL}(\.{LABEL})+(:\d{{1,5}})?$")
LOCAL = re.compile(r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$")


class Embed(BaseModel):
    """The chat as it can be put into another site's page (a SharePoint page, an
    intranet), in a frame. `id` is its name and part of its address, `/embed/<id>`.

    Every conversation there goes to `agent`, never the orchestrator. Who may use
    it is `available_to` and the agent's own list, both; none means administrators
    only. Only pages from `allowed_origins` may show it in a frame
    (`frame-ancestors`), and only they may post metadata to it.
    """

    id: str
    title: str
    description: str = ""
    agent: str
    available_to: list[AudienceEntry] | None = None
    allowed_origins: list[str] = Field(min_length=1)
    """`https://host` of the pages that may show the chat; `https://*.host` for
    every subdomain. `http://localhost` only for a test."""
    greeting: str = ""
    """Shown above an empty chat."""
    session_hours: int = Field(default=8, ge=1, le=24 * 30)
    """How long one sign-in in the frame lasts."""
    metadata: EmbedMetadata = EmbedMetadata()
    enabled: bool = True

    @field_validator("allowed_origins")
    @classmethod
    def _origins(cls, origins: list[str]) -> list[str]:
        cleaned = [o.strip().rstrip("/").lower() for o in origins]
        bad = [o for o in cleaned if not (ORIGIN.match(o) or LOCAL.match(o))]
        if bad:
            raise ValueError(
                f"not an origin (https://host, https://*.host, no path): {', '.join(bad)}"
            )
        return cleaned
