"""
Chat Service — Orchestrates the RAG chat pipeline.
"""

from __future__ import annotations

from typing import Any, Dict, Generator, List, Optional

from backend.rag.pipeline import RAGPipeline, RAGResult
from backend.vectorstore.base import MetadataFilter


class ChatService:
    """High-level chat orchestration with memory management."""

    def __init__(self, rag_pipeline: RAGPipeline, history_limit: int = 20):
        self.rag = rag_pipeline
        self.history_limit = history_limit

    def chat(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        top_k: int = 5,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> RAGResult:
        """Synchronous chat — returns full RAGResult."""
        history = self._trim_history(history or [])
        return self.rag.query(query, history, top_k, metadata_filter)

    def chat_stream(
        self,
        query: str,
        history: Optional[List[Dict[str, str]]] = None,
        top_k: int = 5,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> Generator:
        """Streaming chat — yields tokens, then RAGResult."""
        history = self._trim_history(history or [])
        return self.rag.stream(query, history, top_k, metadata_filter)

    def _trim_history(self, history: List[Dict[str, str]]) -> List[Dict[str, str]]:
        return history[-self.history_limit:]
