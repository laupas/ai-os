from pydantic import BaseModel, Field

from aios.entities.agents.data_access import DataAccess
from aios.entities.storages.storage_sync_source import StorageSyncSource
from aios.entities.users.audience_entry import AudienceEntry


class StorageRequest(BaseModel):
    """A storage as the console sends it. `name` is read only when creating one."""

    name: str | None = None
    description: str = Field(default="", max_length=2000)
    available_to: list[AudienceEntry] | None = None
    writers: list[AudienceEntry] | None = None
    agents: dict[str, DataAccess] = {}
    max_mb: int | None = Field(None, ge=1)
    sync: StorageSyncSource | None = None
