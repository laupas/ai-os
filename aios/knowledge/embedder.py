from abc import ABC, abstractmethod

import numpy as np


class Embedder(ABC):
    """Turns text into unit-length vectors, so a dot product is the cosine. Queries
    and passages are told apart: some models want each marked."""

    @abstractmethod
    def model_id(self) -> str:
        """Which model answers, e.g. `local:multilingual-e5-small`. Vectors of two
        models never mix: an index made with another one is made again."""

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    async def passages(self, texts: list[str]) -> np.ndarray:
        """One float32 row per text."""

    @abstractmethod
    async def query(self, text: str) -> np.ndarray:
        """One float32 vector."""
