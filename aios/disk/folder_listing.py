from pydantic import BaseModel

from aios.disk.folder_entry import FolderEntry


class FolderListing(BaseModel):
    """A folder of one of the three roots, its entries largest first."""

    root: str
    path: str
    """Relative to the root, `/`-separated; empty for the root itself."""
    size: int
    files: int
    entries: list[FolderEntry]
