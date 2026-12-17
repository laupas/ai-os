from pydantic import BaseModel


class DiskRoot(BaseModel):
    """One of the three folders (README, "Where the data is"), with the disk it is on."""

    name: str
    location: str
    """The folder inside the container."""
    inside: str | None
    """The root it lies in when it has no folder of its own (`data`), else None."""
    size: int
    files: int
    disk_total: int
    disk_free: int
