from pydantic import BaseModel, Field

from aios.entities.runners.host_access import HostAccess
from aios.entities.users.audience_entry import AudienceEntry


class RunnerRequest(BaseModel):
    """A runner as the console sends it. `name` is read only when creating one; on a
    change, fields left out keep their value."""

    name: str | None = None
    labels: list[str] = []
    owner_id: str | None = None
    available_to: list[AudienceEntry] | None = None
    max_host_access: HostAccess = HostAccess.SANDBOX
    read_roots: list[str] = []
    write_roots: list[str] = []
    max_parallel: int = Field(default=4, ge=1, le=32)
    overflow: bool = False
    enabled: bool = True
