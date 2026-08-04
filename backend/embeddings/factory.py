"""Embedding factory — create embedding backends by config."""

from __future__ import annotations

from backend.embeddings.base import EmbeddingProtocol
from backend.embeddings.sentence_transformer import SentenceTransformerEmbedding


def create_embeddings(model_name: str = "all-MiniLM-L6-v2") -> EmbeddingProtocol:
    """Factory: returns an embedding backend for the given model name."""
    return SentenceTransformerEmbedding(model_name=model_name)
