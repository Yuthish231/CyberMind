"""
Context Compression
Reduces irrelevant content from retrieved chunks before sending to LLM.
"""

from __future__ import annotations

import re
from dataclasses import replace

from backend.llm.base import LLMProtocol, Message
from backend.rag.hybrid_search import STOP_WORDS, tokenize
from backend.vectorstore.base import SearchResult


def compress_context(
    query: str,
    results: list[SearchResult],
    llm: LLMProtocol | None = None,
) -> list[SearchResult]:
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
    results: list[SearchResult],
    llm: LLMProtocol,
) -> list[SearchResult]:
    """Use LLM to extract relevant portions of each chunk."""
    compressed = []
    for result in results:
        messages = [
            Message(
                role="system",
                content="Extract only the sentences from the document that are relevant "
                "to answering the user's question. Return the relevant text only.",
            ),
            Message(
                role="user",
                content=f"Question: {query}\n\nDocument:\n{result.text}",
            ),
        ]
        text = llm.generate(messages, temperature=0.0, max_tokens=1000).text.strip()
        compressed.append(replace(result, text=text or result.text))
    return compressed


def _keyword_compress(
    query: str,
    results: list[SearchResult],
) -> list[SearchResult]:
    """Extract sentences containing query keywords."""
    keywords = set(tokenize(query)) - STOP_WORDS
    if not keywords:
        return results

    compressed = []
    for result in results:
        sentences = re.split(r"(?<=[.!?])\s+|\n", result.text)
        relevant = [s for s in sentences if keywords & set(tokenize(s))]
        compressed.append(replace(result, text=" ".join(relevant) or result.text))
    return compressed
