from pydantic import BaseModel, ConfigDict, Field


class StoragesConfig(BaseModel):
    """Storages, the folders people and agents keep files in: how large a file may
    be and how many earlier versions of each are kept."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    max_file_mb: int = Field(50, ge=1, le=500)
    """The largest file that is uploaded or saved to a storage, in megabytes."""
    versions: int = Field(5, ge=0, le=100)
    """How many earlier versions of a file are kept when it is replaced or deleted."""
