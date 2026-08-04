"""
Hybrid Search — BM25 + Dense Retrieval + Reciprocal Rank Fusion
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from backend.vectorstore.base import MetadataFilter, SearchResult


class BM25Index:
    """Lightweight BM25 index for sparse retrieval."""

    def __init__(self):
        self._corpus: List[str] = []
        self._metadatas: List[Dict[str, Any]] = []
        self._bm25 = None

    def add(self, texts: List[str], metadatas: List[Dict[str, Any]]) -> None:
        self._corpus.extend(texts)
        self._metadatas.extend(metadatas)
        self._rebuild()

    def _rebuild(self) -> None:
        try:
            from rank_bm25 import BM25Okapi
            tokenized = [doc.lower().split() for doc in self._corpus]
            self._bm25 = BM25Okapi(tokenized)
        except ImportError:
            self._bm25 = None

    def search(self, query: str, top_k: int = 10) -> List[SearchResult]:
        if self._bm25 is None or not self._corpus:
            return []
        tokenized_query = query.lower().split()
        scores = self._bm25.get_scores(tokenized_query)
        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in top_indices:
            if scores[idx] <= 0:
                continue
            meta = self._metadatas[idx]
            results.append(SearchResult(
                text=meta.get("text", self._corpus[idx]),
                source=meta.get("source", "unknown"),
                chunk_id=meta.get("chunk_id", 0),
                score=float(scores[idx]),
                metadata=meta,
            ))
        return results

    def clear(self) -> None:
        self._corpus = []
        self._metadatas = []
        self._bm25 = None

    @property
    def count(self) -> int:
        return len(self._corpus)


def reciprocal_rank_fusion(
    result_lists: List[List[SearchResult]],
    k: int = 60,
    top_k: int = 10,
) -> List[SearchResult]:
    """
    Merge multiple ranked lists using Reciprocal Rank Fusion.
    RRF(d) = Σ 1/(k + rank(d)) across all lists.
    """
    scores: Dict[str, float] = {}
    result_map: Dict[str, SearchResult] = {}

    for results in result_lists:
        for rank, result in enumerate(results):
            key = f"{result.source}_{result.chunk_id}"
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
            if key not in result_map:
                result_map[key] = result

    # Sort by fused score
    sorted_keys = sorted(scores, key=lambda x: scores[x], reverse=True)

    fused_results = []
    for key in sorted_keys[:top_k]:
        result = result_map[key]
        result.score = scores[key]
        fused_results.append(result)
    return fused_results


class HybridSearcher:
    """Combines BM25 sparse + dense vector search via RRF."""

    def __init__(
        self,
        bm25_weight: float = 0.3,
        dense_weight: float = 0.7,
    ):
        self.bm25_index = BM25Index()
        self.bm25_weight = bm25_weight
        self.dense_weight = dense_weight

    def add_documents(self, texts: List[str], metadatas: List[Dict[str, Any]]) -> None:
        self.bm25_index.add(texts, metadatas)

    def search(
        self,
        query: str,
        dense_results: List[SearchResult],
        top_k: int = 10,
    ) -> List[SearchResult]:
        """
        Perform hybrid search: combine dense_results with BM25 results via RRF.
        """
        bm25_results = self.bm25_index.search(query, top_k=top_k * 2)

        if not bm25_results:
            return dense_results[:top_k]

        return reciprocal_rank_fusion(
            [dense_results, bm25_results],
            top_k=top_k,
        )

    def clear(self) -> None:
        self.bm25_index.clear()
