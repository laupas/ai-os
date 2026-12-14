from pydantic import BaseModel


class LocalImageModelFile(BaseModel):
    """One file of a local image model, as it lies on Hugging Face."""

    repo: str
    path: str
    """Its path in the repository."""
    saved_as: str
    """Its name in the model's folder in the data dir."""
