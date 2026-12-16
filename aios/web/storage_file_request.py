from pydantic import BaseModel, Field


class StorageFileRequest(BaseModel):
    """A file operation the console asks for: a folder to make (`path`), a move
    (`path` to `to`), a version to restore (`path`, `version`), or an artifact to
    keep (`artifact` into the folder `path`, under `name` or its own)."""

    path: str = Field(default="", max_length=2000)
    to: str | None = Field(None, max_length=2000)
    version: str | None = None
    artifact: str | None = None
    name: str | None = Field(None, max_length=200)
