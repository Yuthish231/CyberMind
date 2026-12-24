"""
Document Service — Orchestrates document ingestion pipeline.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from backend.config.settings import Settings, get_settings
from backend.embeddings.base import EmbeddingProtocol
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.metadata_extractor import extract_metadata
from backend.ingestion.processor import DocumentError, DocumentProcessor
from backend.knowledge_graph.graph import KnowledgeGraph
from backend.vectorstore.base import VectorStoreProtocol


class DocumentService:
    """Orchestrates the full document ingestion pipeline."""

    def __init__(
        self,
        processor: DocumentProcessor,
        chunker: SemanticChunker,
        embeddings: EmbeddingProtocol,
        vector_store: VectorStoreProtocol,
        knowledge_graph: KnowledgeGraph | None = None,
        extractor: IOCExtractor | None = None,
        settings: Settings | None = None,
    ):
        self.processor = processor
        self.chunker = chunker
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.knowledge_graph = knowledge_graph
        self.settings = settings or get_settings()
        self._extractor = extractor or IOCExtractor()
        self._lock = threading.Lock()  # one ingestion at a time (UI sessions share this)

    def ingest_file(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> tuple[int, bool, dict[str, Any]]:
        """
        Extract → chunk → tag → embed → store → update the knowledge graph.

        Returns: (total_chunks, was_duplicate, stats)
        Raises DocumentError (with a user-readable message) if the file is unusable.
        """
        s = self.settings
        ext = Path(filename).suffix.lower()
        if ext not in s.allowed_extensions:
            raise DocumentError(f"Unsupported file type: {ext or 'no extension'}")
        if len(file_bytes) > s.max_upload_size_mb * 1024 * 1024:
            raise DocumentError(f"File too large (max {s.max_upload_size_mb} MB)")

        text = self.processor.process_file(file_bytes, filename)
        doc_hash = self.vector_store.compute_doc_hash(text)

        with self._lock:
            if self.vector_store.is_document_indexed(doc_hash):
                return self.vector_store.count, True, {"status": "duplicate"}

            source = self._unique_source(filename)
            texts = [c.text for c in self.chunker.chunk_text(text, source=source)]
            metadatas = [
                {
                    **extract_metadata(chunk, source=source),
                    "text": chunk,
                    "chunk_id": i,
                    "doc_hash": doc_hash,
                }
                for i, chunk in enumerate(texts)
            ]
            total = self.vector_store.add(texts, self.embeddings.embed_documents(texts), metadatas)

            iocs = self._extractor.extract(text)
            if self.knowledge_graph:
                self.knowledge_graph.add_from_iocs(iocs, source_doc=source)

        words = sum(len(t.split()) for t in texts)
        return (
            total,
            False,
            {
                "source": source,
                "num_chunks": len(texts),
                "total_words": words,
                "avg_chunk_words": words // len(texts),
                "metadata_extracted": {k: len(v) for k, v in iocs.items()},
            },
        )

    def _unique_source(self, filename: str) -> str:
        """Chunks are identified by (source, chunk id), so a different document that
        reuses a file name becomes "report (2).pdf"."""
        existing = self.vector_store.get_sources()
        path, name, n = Path(filename), filename, 2
        while name in existing:
            name, n = f"{path.stem} ({n}){path.suffix}", n + 1
        return name

    def rebuild_knowledge_graph(self) -> None:
        """Recreate the in-memory graph from the stored chunks (after a restart)."""
        if not self.knowledge_graph:
            return
        self.knowledge_graph.clear()
        by_source: dict[str, list[dict[str, Any]]] = {}
        for meta in self.vector_store.get_all_metadata():
            by_source.setdefault(meta.get("source", "unknown"), []).append(meta)
        for source, chunks in by_source.items():
            iocs = self._extractor.extract_from_chunks(chunks)
            self.knowledge_graph.add_from_iocs(iocs, source_doc=source)

    def get_indexed_documents(self) -> dict[str, int]:
        return self.vector_store.get_sources()

    def clear(self) -> None:
        with self._lock:
            self.vector_store.clear()
            if self.knowledge_graph:
                self.knowledge_graph.clear()
