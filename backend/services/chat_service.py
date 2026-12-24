"""
Chat Service — Orchestrates the RAG chat pipeline.
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from backend.rag.pipeline import RAGPipeline, RAGResult


class ChatService:
    """High-level chat orchestration with memory management."""

    def __init__(self, rag_pipeline: RAGPipeline, history_limit: int = 20):
        self.rag = rag_pipeline
        self.history_limit = history_limit

    def chat(
        self,
        query: str,
        history: list[dict[str, Any]] | None = None,
        **options: Any,
    ) -> RAGResult:
        """Synchronous chat — returns full RAGResult. Options as in RAGPipeline.query."""
        return self.rag.query(query, self._trim_history(history), **options)

    def chat_stream(
        self,
        query: str,
        history: list[dict[str, Any]] | None = None,
        **options: Any,
    ) -> Generator[str | RAGResult, None, None]:
        """Streaming chat — yields tokens, then RAGResult. Options as in RAGPipeline.stream."""
        return self.rag.stream(query, self._trim_history(history), **options)

    def _trim_history(self, history: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        return (history or [])[-self.history_limit :] if self.history_limit > 0 else []
