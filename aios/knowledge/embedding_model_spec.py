from typing import Literal

from pydantic import BaseModel


class EmbeddingModelSpec(BaseModel):
    """An ONNX sentence-embedding model ai-os offers to download for local
    knowledge search, and how to use it."""

    name: str
    repo: str
    """The ONNX conversion on Hugging Face."""
    onnx_file: str
    """The model inside `repo`; saved as `model.onnx`."""
    size_mb: int
    note: str
    licence: str
    dimensions: int
    pooling: Literal["mean", "cls"]
    query_prefix: str = ""
    passage_prefix: str = ""
    max_tokens: int = 512
