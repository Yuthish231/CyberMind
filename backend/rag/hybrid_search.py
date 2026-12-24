"""
Hybrid Search — BM25 + Dense Retrieval + Reciprocal Rank Fusion
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from backend.vectorstore.base import MetadataFilter, SearchResult

# Keeps identifiers whole (cve-2021-40444, t1566.001, 10.0.0.1) while dropping the
# punctuation around words, so "APT28?" and "CVE-2021-40444." still match.
_TOKEN = re.compile(r"\w+(?:[-.]\w+)*")


STOP_WORDS = frozenset(
    [
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "what",
        "which",
        "who",
        "whom",
        "where",
        "when",
        "how",
        "why",
        "if",
        "and",
        "or",
        "not",
        "in",
        "of",
        "to",
        "for",
        "with",
        "on",
        "at",
        "by",
        "from",
        "do",
        "does",
        "did",
        "this",
        "that",
        "these",
        "those",
        "it",
        "its",
        "as",
        "about",
        "any",
        "all",
        "me",
    ]
)


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for token in _TOKEN.findall(text.lower()):
        tokens.append(token)
        parts = re.split(r"[-.]", token)
        if len(parts) > 1:  # "spear-phishing" should also match "phishing"
            tokens.extend(p for p in parts if p.isalpha())
    return tokens


class _BM25(BM25Okapi):
    """BM25 with an always-positive IDF.

    BM25Okapi scores a term zero or negative once half the chunks contain it, which
    makes it return nothing for small collections (one report, a few chunks).
    """

    def _calc_idf(self, nd: dict[str, int]) -> None:
        for word, freq in nd.items():
            self.idf[word] = math.log(1 + (self.corpus_size - freq + 0.5) / (freq + 0.5))


class BM25Index:
    """Lightweight BM25 index for sparse retrieval."""

    def __init__(self) -> None:
        self._metadatas: list[dict[str, Any]] = []
        self._bm25: _BM25 | None = None

    def build(self, metadatas: list[dict[str, Any]]) -> None:
        """(Re)build the index from chunk metadata dicts, each with a ``text``."""
        self._metadatas = list(metadatas)
        tokenized = [tokenize(m.get("text", "")) for m in self._metadatas]
        self._bm25 = _BM25(tokenized) if any(tokenized) else None

    def search(
        self,
        query: str,
        top_k: int = 10,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[SearchResult]:
        if self._bm25 is None:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        results: list[SearchResult] = []
        for idx in np.argsort(-scores, kind="stable"):
            if scores[idx] <= 0 or len(results) >= top_k:
                break
            meta = self._metadatas[idx]
            if metadata_filter and not metadata_filter.matches(meta):
                continue
            results.append(
                SearchResult(
                    text=meta["text"],
                    source=meta.get("source", "unknown"),
                    chunk_id=meta.get("chunk_id", 0),
                    score=float(scores[idx]),
                    metadata=meta,
                )
            )
        return results

    @property
    def count(self) -> int:
        return len(self._metadatas)


def reciprocal_rank_fusion(
    result_lists: Sequence[list[SearchResult]],
    k: int = 60,
    top_k: int = 10,
    weights: Sequence[float] | None = None,
) -> list[SearchResult]:
    """
    Merge multiple ranked lists using (weighted) Reciprocal Rank Fusion.
    RRF(d) = Σ w / (k + rank(d)) across all lists.

    Returns copies carrying the fused score; the input results are left untouched.
    """
    weights = weights or [1.0] * len(result_lists)
    scores: dict[tuple[str, int], float] = {}
    first_seen: dict[tuple[str, int], SearchResult] = {}

    for results, weight in zip(result_lists, weights, strict=True):
        for rank, result in enumerate(results):
            key = (result.source, result.chunk_id)
            scores[key] = scores.get(key, 0.0) + weight / (k + rank + 1)
            first_seen.setdefault(key, result)

    ranked = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [replace(first_seen[key], score=scores[key]) for key in ranked[:top_k]]


class HybridSearcher:
    """Combines BM25 sparse + dense vector search via RRF."""

    def __init__(self, bm25_weight: float = 0.3, dense_weight: float = 0.7):
        self.bm25_index = BM25Index()
        self.bm25_weight = bm25_weight
        self.dense_weight = dense_weight

    def search(
        self,
        query: str,
        dense_results: list[SearchResult],
        top_k: int = 10,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[SearchResult]:
        """
        Fuse dense results with BM25 results. The fused *order* is returned, but each
        result keeps its cosine similarity as score: RRF values (≤ 0.02) say nothing
        about relevance, and the score is shown to the user and drives confidence.
        """
        bm25_results = self.bm25_index.search(query, top_k * 2, metadata_filter)
        if not bm25_results:
            return dense_results[:top_k]

        fused = reciprocal_rank_fusion(
            [dense_results, bm25_results],
            top_k=top_k,
            weights=[self.dense_weight, self.bm25_weight],
        )
        similarity = {(r.source, r.chunk_id): r.score for r in dense_results}
        # A keyword-only hit ranked below every dense result, so it is at most as similar.
        floor = min(similarity.values(), default=0.0)
        return [replace(r, score=similarity.get((r.source, r.chunk_id), floor)) for r in fused]
