from pydantic import BaseModel


class SyncedFile(BaseModel):
    """What the last sync brought of one file: enough to tell whether it changed."""

    remote_id: str
    version: str
    """The source's version tag (Graph `cTag`, Drive `md5Checksum` or `version`)."""
    size: int
