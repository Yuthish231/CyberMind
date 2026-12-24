"""VectorStore factory — create backends by config."""

from __future__ import annotations

from typing import Literal

from backend.vectorstore.base import VectorStoreProtocol


def create_vector_store(
    backend: Literal["faiss", "chroma"] = "faiss",
    dimension: int = 384,
    index_dir: str = "data/faiss_index",
    chroma_collection: str = "cybermind",
    chroma_persist_dir: str = "data/chroma",
    embedding_model: str = "",
) -> VectorStoreProtocol:
    """Factory: returns a vector store backend."""
    if backend == "chroma":
        from backend.vectorstore.chroma_store import ChromaVectorStore

        return ChromaVectorStore(
            collection_name=chroma_collection,
            persist_dir=chroma_persist_dir,
        )
    from backend.vectorstore.faiss_store import FAISSVectorStore

    return FAISSVectorStore(
        index_dir=index_dir, dimension=dimension, embedding_model=embedding_model
    )
