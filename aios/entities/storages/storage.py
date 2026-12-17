import re
from typing import ClassVar

from pydantic import BaseModel, Field

from aios.entities.agents.data_access import DataAccess
from aios.entities.storages.storage_sync_source import StorageSyncSource
from aios.entities.users.audience_entry import AudienceEntry


class Storage(BaseModel):
    """A folder of files that people and agents keep: reports an agent wrote,
    documents uploaded in the console, what knowledge collections index. `id` is its
    name; the file is `storages/<id>.yaml` in the configuration repository, the files
    are in `<data>/storages/<id>/files`.

    People in `available_to` read it, those of them in `writers` also change it
    (none: administrators only). An agent reaches it as far as `agents` says, and
    never further than the user it works for: it writes only for a writer.
    Checked on every call (`StorageAccess`)."""

    NAME: ClassVar[re.Pattern[str]] = re.compile(r"^[a-z][a-z0-9-]{0,40}$")

    id: str
    title: str
    description: str = ""
    """What belongs in it; agents read it to decide what to keep there."""
    available_to: list[AudienceEntry] | None = None
    writers: list[AudienceEntry] | None = None
    """Who of those it is available to may also upload, change and delete."""
    agents: dict[str, DataAccess] = {}
    """The agents granted it: `read`, `ask` (write after the user said yes) or
    `write`."""
    max_mb: int | None = Field(None, ge=1)
    """How much the storage may hold, in megabytes; None: no limit beyond the disk."""
    sync: StorageSyncSource | None = None
    """A SharePoint or Google Drive folder the storage mirrors: then only the sync
    changes its files, run by a trigger with its user's sign-in (`StorageSync`)."""

    @property
    def name(self) -> str:
        return self.id
