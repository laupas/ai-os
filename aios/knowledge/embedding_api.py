import aiohttp
import numpy as np

BATCH = 64


class EmbeddingApi:
    """Texts posted to an OpenAI-style embeddings endpoint (OpenAI's own, Azure
    OpenAI's v1 API, or Voyage AI's), answered as unit-length float32 rows. `extra`
    goes into every request body, e.g. Voyage's `input_type`."""

    TIMEOUT = aiohttp.ClientTimeout(total=120)

    @classmethod
    async def embed(
        cls,
        url: str,
        headers: dict[str, str],
        model: str,
        texts: list[str],
        extra: dict[str, str] | None = None,
    ) -> np.ndarray:
        rows: list[list[float]] = []
        async with aiohttp.ClientSession(headers=headers, timeout=cls.TIMEOUT) as session:
            for start in range(0, len(texts), BATCH):
                batch = texts[start : start + BATCH]
                async with session.post(
                    url, json={"model": model, "input": batch, **(extra or {})}
                ) as response:
                    body = await response.json(content_type=None)
                    if response.status >= 300:
                        raise RuntimeError(f"embedding failed ({response.status}): {body}")
                    data = sorted(body.get("data", []), key=lambda d: d.get("index", 0))
                    if len(data) != len(batch):
                        raise RuntimeError("the embedding service answered the wrong number")
                    rows += [d["embedding"] for d in data]
        matrix = np.array(rows, dtype=np.float32)
        if not len(matrix):
            return matrix.reshape(0, 0)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.clip(norms, 1e-12, None)
