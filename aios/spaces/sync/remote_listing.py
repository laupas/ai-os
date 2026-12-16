from pydantic import BaseModel

from aios.spaces.sync.remote_file import RemoteFile


class RemoteListing(BaseModel):
    """What a folder holds, and what of it cannot be fetched, each with why."""

    files: list[RemoteFile] = []
    skipped: list[str] = []
