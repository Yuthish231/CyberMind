"""
SentenceTransformer Embedding Backend
Supports multiple models: MiniLM, BGE, Nomic, E5, Instructor.
"""

from __future__ import annotations

import logging
import re
import zlib

import numpy as np

from backend.embeddings.base import EmbeddingProtocol

logger = logging.getLogger(__name__)

# Model name → expected dimension mapping
MODEL_DIMENSIONS = {
    "all-MiniLM-L6-v2": 384,
    "BAAI/bge-small-en-v1.5": 384,
    "BAAI/bge-base-en-v1.5": 768,
    "nomic-ai/nomic-embed-text-v1.5": 768,
    "intfloat/e5-small-v2": 384,
    "intfloat/e5-base-v2": 768,
    "hkunlp/instructor-xl": 768,
}


class SentenceTransformerEmbedding(EmbeddingProtocol):
    """Wraps sentence-transformers for document/query embedding."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self._model_name = model_name
        self._model = None
        self._dim: int = MODEL_DIMENSIONS.get(model_name, 384)
        self._load_model()

    def _load_model(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self._model_name)
            self._dim = int(model.encode(["dimension probe"], show_progress_bar=False).shape[1])
            self._model = model
        except Exception as exc:
            logger.error(
                "Could not load embedding model %s (%s); using hashed keyword vectors instead",
                self._model_name,
                exc,
            )

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        if self._model is None:
            return self._fallback_embed(texts)
        return self._model.encode(
            texts, convert_to_numpy=True, show_progress_bar=False, normalize_embeddings=True
        )

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def model_name(self) -> str:
        """Identifies the vector space: vectors from different names never mix."""
        return self._model_name if self._model is not None else "hashed-keywords"

    # ── Fallback: hashed bag-of-words ─────────────────────────────────────────
    def _fallback_embed(self, texts: list[str]) -> np.ndarray:
        """Keyword vectors for when SentenceTransformer is unavailable.

        Hashing gives documents and queries the same fixed-size space, which a
        per-call vocabulary cannot.
        """
        vectors = np.zeros((len(texts), self._dim), dtype=np.float32)
        for row, text in zip(vectors, texts, strict=True):
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                row[zlib.crc32(token.encode()) % self._dim] += 1.0
            np.log1p(row, out=row)
            norm = np.linalg.norm(row)
            if norm > 0:
                row /= norm
        return vectors
