"""
Context Compression
Reduces irrelevant content from retrieved chunks before sending to LLM.
"""

from __future__ import annotations

from typing import List, Optional

from backend.llm.base import LLMProtocol, Message
from backend.vectorstore.base import SearchResult


def compress_context(
    query: str,
    results: List[SearchResult],
    llm: Optional[LLMProtocol] = None,
) -> List[SearchResult]:
    """
    Compress retrieved chunks by extracting only query-relevant sentences.
    Uses LLM if available, otherwise falls back to keyword matching.
    """
    if not results:
        return results

    if llm and llm.is_available():
        return _llm_compress(query, results, llm)
    return _keyword_compress(query, results)


def _llm_compress(
    query: str,
    results: List[SearchResult],
    llm: LLMProtocol,
) -> List[SearchResult]:
    """Use LLM to extract relevant portions of each chunk."""
    compressed = []
    for result in results:
        try:
            messages = [
                Message(
                    role="system",
                    content="Extract only the sentences from the document that are relevant "
                    "to answering the user's question. Return the relevant text only.",
                ),
                Message(
                    role="user",
                    content=f"Question: {query}\n\nDocument:\n{result.text[:3000]}",
                ),
            ]
            response = llm.generate(messages, temperature=0.0, max_tokens=1000)
            if response.text.strip():
                compressed_result = SearchResult(
                    text=response.text.strip(),
                    source=result.source,
                    chunk_id=result.chunk_id,
                    score=result.score,
                    metadata=result.metadata,
                )
                compressed.append(compressed_result)
            else:
                compressed.append(result)
        except Exception:
            compressed.append(result)
    return compressed


def _keyword_compress(
    query: str,
    results: List[SearchResult],
) -> List[SearchResult]:
    """Extract sentences containing query keywords."""
    import re

    keywords = set(query.lower().split()) - {
        "the", "a", "an", "is", "are", "what", "where", "when",
        "how", "why", "if", "and", "or", "not", "in", "of", "to",
        "for", "with", "on", "at", "by", "from",
    }
    if not keywords:
        return results

    compressed = []
    for result in results:
        sentences = re.split(r"(?<=[.!?])\s+", result.text)
        relevant = [
            s for s in sentences
            if any(kw in s.lower() for kw in keywords)
        ]
        if relevant:
            compressed_text = " ".join(relevant)
            compressed.append(SearchResult(
                text=compressed_text,
                source=result.source,
                chunk_id=result.chunk_id,
                score=result.score,
                metadata=result.metadata,
            ))
        else:
            compressed.append(result)
    return compressed
