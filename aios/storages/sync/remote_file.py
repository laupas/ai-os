from pydantic import BaseModel


class RemoteFile(BaseModel):
    """A file in the folder a storage mirrors, as its service lists it."""

    path: str
    """Below the folder, `/`-separated, with the ending it is saved under."""
    remote_id: str
    version: str
    """Changes whenever the content does (Graph `cTag`, Drive `md5Checksum`/`version`)."""
    size: int | None = None
    """None for a Google file that is exported: its size is known only after."""
    web_url: str | None = None
    """Where a person opens it."""
    download: str
    """The service's address of its bytes (or of its export)."""
