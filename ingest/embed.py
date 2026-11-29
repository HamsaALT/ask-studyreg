"""Turn text into vectors with a local multilingual model (intfloat/multilingual-e5-base).

E5 models are trained with two prefixes: "query: " for questions and "passage: " for the
texts being searched. Leaving them out measurably hurts retrieval, so they are added here,
in one place, for both ingestion and the API.
"""

from collections.abc import Sequence
from typing import Any, Protocol

QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "


class Embedder(Protocol):
    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class E5Embedder:
    def __init__(self, model_name: str, batch_size: int = 16, model: Any = None) -> None:
        if model is None:
            # Imported here so that importing this module (e.g. in the API or tests)
            # doesn't load PyTorch.
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(model_name)
        self._model = model
        self._batch_size = batch_size

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(
            texts,
            batch_size=self._batch_size,
            normalize_embeddings=True,  # unit length: cosine similarity == dot product
            show_progress_bar=False,
        )
        return [[float(x) for x in vector] for vector in vectors]

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode([PASSAGE_PREFIX + text for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._encode([QUERY_PREFIX + text])[0]
