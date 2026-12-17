import re

from pydantic import BaseModel, Field, field_validator, model_validator

from aios.entities.embeds.embed_access_mode import EmbedAccessMode
from aios.entities.embeds.embed_appearance import EmbedAppearance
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
    access: EmbedAccessMode = EmbedAccessMode.SIGNED_IN
    appearance: EmbedAppearance = EmbedAppearance()
    guest_user: str | None = None
    """With anonymous access: the user every visitor chats as (its id). Only the
    chat right, nothing more (`EmbedAccess.guest_problem`)."""
    allow_images: bool = False
    """Whether visitors may send images (pasted, dropped or picked) to the agent."""
    knowledge: list[str] = []
    """Knowledge collections the chat answers from: its agent may search these and
    no others here, and is told to answer from them only. Each must be granted to
    the agent and available to whoever uses the chat (an anonymous embed's guest
    user). Empty: whatever the agent is granted, with no such instruction."""
    allow_voice: bool = False
    """Whether the chat shows a microphone, for those with the `voice` right. The
    page around it must let the frame use it (`allow="microphone"`)."""
    enabled: bool = True

    def allows(self, origin: str) -> bool:
        """Whether a page of `origin` is one of `allowed_origins`."""
        origin = origin.lower()
        for allowed in self.allowed_origins:
            scheme, star, host = allowed.partition("*.")
            if not star and allowed == origin:
                return True
            if star and origin.startswith(scheme) and origin[len(scheme) :].endswith(f".{host}"):
                return True
        return False

    @property
    def anonymous(self) -> bool:
        return self.access is EmbedAccessMode.ANONYMOUS

    @model_validator(mode="after")
    def _guest(self) -> "Embed":
        if self.anonymous and not self.guest_user:
            raise ValueError("anonymous access needs a guest user")
        return self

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
