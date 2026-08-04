"""
SentenceTransformer Embedding Backend
Supports multiple models: MiniLM, BGE, Nomic, E5, Instructor.
"""

from __future__ import annotations

from typing import List, Optional

import numpy as np

from backend.embeddings.base import EmbeddingProtocol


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
        self._dim: Optional[int] = MODEL_DIMENSIONS.get(model_name)
        self._load_model()

    def _load_model(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_name)
            self._dim = self._model.get_sentence_embedding_dimension()
        except Exception as exc:
            print(f"[Embedding] Failed to load {self._model_name}: {exc}")
            self._model = None
            if self._dim is None:
                self._dim = 384  # fallback

    def embed_documents(self, texts: List[str]) -> np.ndarray:
        if self._model is None:
            return self._fallback_embed(texts)
        return self._model.encode(
            texts, convert_to_numpy=True, show_progress_bar=False, normalize_embeddings=True
        )

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])

    @property
    def dimension(self) -> int:
        return self._dim or 384

    @property
    def model_name(self) -> str:
        return self._model_name

    # ── Fallback: TF-IDF ──────────────────────────────────────────────────────
    def _fallback_embed(self, texts: List[str]) -> np.ndarray:
        """Minimal TF-IDF bag-of-words when SentenceTransformer unavailable."""
        import math
        import re
        from collections import Counter, defaultdict

        def tokenise(t: str) -> list:
            return re.sub(r"[^a-z0-9 ]", " ", t.lower()).split()

        tokenised = [tokenise(t) for t in texts]
        vocab = sorted({w for toks in tokenised for w in toks})
        word2idx = {w: i for i, w in enumerate(vocab)}
        n_docs = len(tokenised)

        df: dict = defaultdict(int)
        for toks in tokenised:
            for w in set(toks):
                df[w] += 1

        vectors = []
        for toks in tokenised:
            tf = Counter(toks)
            v = np.zeros(max(len(vocab), 1), dtype=np.float32)
            for w, c in tf.items():
                if w in word2idx:
                    idf = math.log((n_docs + 1) / (df[w] + 1)) + 1
                    v[word2idx[w]] = (1 + math.log(c)) * idf
            norm = np.linalg.norm(v)
            vectors.append(v / norm if norm > 0 else v)

        return np.stack(vectors)
