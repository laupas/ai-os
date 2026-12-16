from typing import Literal

from pydantic import BaseModel


class UploadSource(BaseModel):
    """Files uploaded to the collection in the console, kept in the data dir."""

    type: Literal["upload"] = "upload"
    link_base: str | None = None
    """Where the masters of these files are for people (a SharePoint library): a
    passage's link is this plus the file's name. None: passages carry no link."""
