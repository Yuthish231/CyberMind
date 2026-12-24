"""
Cross-Encoder Re-ranker
Re-ranks retrieved results using a cross-encoder model for better precision.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import replace

import numpy as np

from backend.vectorstore.base import SearchResult

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    """Re-ranks search results using a cross-encoder model (loaded on first use)."""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L6-v2"):
        self._model_name = model_name
        self._model = None
        self._tried = False
        self._lock = threading.Lock()

    def load(self) -> bool:
        """Load the model once; returns False (and stays off) if that fails."""
        with self._lock:
            if not self._tried:
                self._tried = True
                try:
                    from sentence_transformers import CrossEncoder

                    self._model = CrossEncoder(self._model_name, max_length=512)
                except Exception as e:
                    logger.error("Reranker %s could not be loaded: %s", self._model_name, e)
        return self._model is not None

    def rerank(
        self,
        query: str,
        results: list[SearchResult],
        top_k: int = 5,
    ) -> list[SearchResult]:
        """
        Re-rank search results using the cross-encoder; scores become 0–1 relevance.
        Falls back to the original ranking if the model is unavailable.
        """
        if not results or not self.load():
            return results[:top_k]
        try:
            pairs = [(query, r.text) for r in results]
            scores = np.asarray(self._model.predict(pairs, show_progress_bar=False), float)
        except Exception as e:
            logger.error("Reranking failed: %s", e)
            return results[:top_k]

        if scores.min() < 0 or scores.max() > 1:  # raw logits
            scores = 1 / (1 + np.exp(-scores))
        scored = [replace(r, score=float(s)) for r, s in zip(results, scores, strict=True)]
        return sorted(scored, key=lambda r: r.score, reverse=True)[:top_k]
