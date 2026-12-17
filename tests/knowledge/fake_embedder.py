import hashlib
import re

import numpy as np

from aios.knowledge.embedder import Embedder

DIMENSIONS = 64
# Words that mean the same thing land on the same dimension: a stand-in for what a
# real model knows, so a question worded unlike the text still finds it by meaning.
CONCEPTS = {
    "deviation": "deviation",
    "deviations": "deviation",
    "nonconformity": "deviation",
    "abweichung": "deviation",
    "mistake": "deviation",
    "error": "deviation",
    "report": "report",
    "reported": "report",
    "notify": "report",
    "tell": "report",
    "inform": "report",
    "days": "time",
    "hours": "time",
    "deadline": "time",
    "when": "time",
    "quickly": "time",
}


class FakeEmbedder(Embedder):
    """Deterministic vectors from the words of a text, with a few synonyms folded
    together. `model` and `available` are what Settings → Knowledge would say."""

    def __init__(self, model: str = "fake:one", available: bool = True) -> None:
        self.model = model
        self.available = available
        self.passages_embedded = 0
        self.fail = False

    def model_id(self) -> str:
        return self.model

    def is_available(self) -> bool:
        return self.available

    async def passages(self, texts: list[str]) -> np.ndarray:
        self.passages_embedded += len(texts)
        return np.vstack([self._vector(t) for t in texts]) if texts else np.zeros((0, DIMENSIONS))

    async def query(self, text: str) -> np.ndarray:
        if self.fail:
            raise RuntimeError("the embedding service is down")
        return self._vector(text)

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(DIMENSIONS, dtype=np.float32)
        for word in re.findall(r"\w+", text.lower()):
            if word not in CONCEPTS:
                continue
            digest = hashlib.sha256(CONCEPTS[word].encode()).digest()
            vector[digest[0] % DIMENSIONS] += 1.0
        vector[DIMENSIONS - 1] += 0.01
        return vector / np.linalg.norm(vector)
