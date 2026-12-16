from pydantic import BaseModel, Field

from aios.entities.agents.data_access import DataAccess
from aios.entities.spaces.space_sync_source import SpaceSyncSource
from aios.entities.users.audience_entry import AudienceEntry


class SpaceRequest(BaseModel):
    """A space as the console sends it. `name` is read only when creating one."""

    name: str | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    available_to: list[AudienceEntry] | None = None
    writers: list[AudienceEntry] | None = None
    agents: dict[str, DataAccess] = {}
    max_mb: int | None = Field(None, ge=1)
    sync: SpaceSyncSource | None = None
