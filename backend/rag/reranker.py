"""
Cross-Encoder Re-ranker
Re-ranks retrieved results using a cross-encoder model for better precision.
"""

from __future__ import annotations

from typing import List, Optional

from backend.vectorstore.base import SearchResult


class CrossEncoderReranker:
    """Re-ranks search results using a cross-encoder model."""

    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3"):
        self._model_name = model_name
        self._model = None
        self._init_model()

    def _init_model(self) -> None:
        try:
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(self._model_name)
        except ImportError:
            print("[Reranker] sentence-transformers CrossEncoder not available")
        except Exception as e:
            print(f"[Reranker] Failed to load {self._model_name}: {e}")

    def rerank(
        self,
        query: str,
        results: List[SearchResult],
        top_k: int = 5,
    ) -> List[SearchResult]:
        """
        Re-rank search results using cross-encoder.
        Falls back to original ranking if model unavailable.
        """
        if not self._model or not results:
            return results[:top_k]

        try:
            pairs = [(query, r.text) for r in results]
            scores = self._model.predict(pairs)

            for result, score in zip(results, scores):
                result.score = float(score)

            reranked = sorted(results, key=lambda r: r.score, reverse=True)
            return reranked[:top_k]
        except Exception as e:
            print(f"[Reranker] Error: {e}")
            return results[:top_k]

    @property
    def is_available(self) -> bool:
        return self._model is not None
