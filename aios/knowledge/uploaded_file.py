from datetime import datetime

from pydantic import BaseModel


class UploadedFile(BaseModel):
    """A file uploaded to a collection, as the console lists it."""

    name: str
    size: int
    modified_at: datetime
