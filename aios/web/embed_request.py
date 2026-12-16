from pydantic import BaseModel

from aios.entities.embeds.embed_access_mode import EmbedAccessMode
from aios.entities.embeds.embed_appearance import EmbedAppearance
from aios.entities.embeds.embed_metadata import EmbedMetadata


class EmbedRequest(BaseModel):
    """An embedded chat as the console sends it. `name` is read only when creating
    one; the rest is checked by `Embed`."""

    name: str | None = None
    title: str
    description: str = ""
    agent: str
    available_to: list[str] | None = None
    allowed_origins: list[str]
    greeting: str = ""
    session_hours: int = 8
    metadata: EmbedMetadata = EmbedMetadata()
    access: EmbedAccessMode = EmbedAccessMode.SIGNED_IN
    appearance: EmbedAppearance = EmbedAppearance()
    guest_user: str | None = None
    allow_images: bool = False
    knowledge: list[str] = []
    allow_voice: bool = False
    enabled: bool = True
