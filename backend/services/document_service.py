"""
Document Service — Orchestrates document ingestion pipeline.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from backend.config.settings import Settings, get_settings
from backend.embeddings.base import EmbeddingProtocol
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import Chunk, SemanticChunker
from backend.ingestion.metadata_extractor import extract_metadata
from backend.ingestion.processor import DocumentProcessor
from backend.knowledge_graph.graph import KnowledgeGraph
from backend.rag.hybrid_search import HybridSearcher
from backend.vectorstore.base import VectorStoreProtocol


class DocumentService:
    """Orchestrates the full document ingestion pipeline."""

    def __init__(
        self,
        processor: DocumentProcessor,
        chunker: SemanticChunker,
        embeddings: EmbeddingProtocol,
        vector_store: VectorStoreProtocol,
        knowledge_graph: Optional[KnowledgeGraph] = None,
        hybrid_searcher: Optional[HybridSearcher] = None,
        settings: Optional[Settings] = None,
    ):
        self.processor = processor
        self.chunker = chunker
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.knowledge_graph = knowledge_graph
        self.hybrid_searcher = hybrid_searcher
        self.settings = settings or get_settings()
        self._ioc_extractor = IOCExtractor()

    def ingest_file(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> Tuple[int, bool, Dict[str, Any]]:
        """
        Full ingestion pipeline:
        1. Extract text
        2. Chunk with sentence boundaries
        3. Extract metadata per chunk
        4. Embed and store
        5. Update BM25 index
        6. Update knowledge graph

        Returns: (total_chunks, was_duplicate, stats)
        """
        # Step 1: Extract + clean text
        text = self.processor.process_file(file_bytes, filename)
        if not text.strip():
            return 0, False, {"error": "No text extracted"}

        # Check for duplicate
        from backend.vectorstore.faiss_store import FAISSVectorStore
        if isinstance(self.vector_store, FAISSVectorStore):
            doc_hash = self.vector_store.compute_doc_hash([text])
            if self.vector_store.is_document_indexed(doc_hash):
                return self.vector_store.count, True, {"status": "duplicate"}

        # Step 2: Chunk
        doc_metadata = extract_metadata(text, source=filename)
        chunks = self.chunker.chunk_text(text, source=filename, metadata=doc_metadata)

        if not chunks:
            return 0, False, {"error": "No chunks created"}

        # Step 3: Prepare texts and metadata
        texts = [c.text for c in chunks]
        metadatas = [c.to_dict() for c in chunks]

        # Enrich each chunk's metadata
        for meta in metadatas:
            chunk_meta = extract_metadata(meta["text"], source=filename)
            meta.update({
                k: v for k, v in chunk_meta.items()
                if k not in ("source",) and v  # don't overwrite source, skip empty
            })

        # Step 4: Embed
        embeddings = self.embeddings.embed_documents(texts)

        # Step 5: Store
        total = self.vector_store.add(texts, embeddings, metadatas)

        # Mark as indexed (FAISS only)
        if isinstance(self.vector_store, FAISSVectorStore):
            self.vector_store.mark_document_indexed(
                self.vector_store.compute_doc_hash([text])
            )

        # Step 6: Update BM25 index
        if self.hybrid_searcher:
            self.hybrid_searcher.add_documents(texts, metadatas)

        # Step 7: Update knowledge graph
        if self.knowledge_graph:
            iocs = self._ioc_extractor.extract(text)
            self.knowledge_graph.add_from_iocs(iocs, source_doc=filename)

        stats = {
            "num_chunks": len(chunks),
            "total_words": sum(len(t.split()) for t in texts),
            "avg_chunk_words": sum(len(t.split()) for t in texts) // max(len(texts), 1),
            "metadata_extracted": {
                k: len(v) for k, v in doc_metadata.items()
                if isinstance(v, list) and v
            },
        }

        return total, False, stats

    def get_indexed_documents(self) -> Dict[str, int]:
        return self.vector_store.get_sources()

    def clear(self) -> None:
        self.vector_store.clear()
        if self.hybrid_searcher:
            self.hybrid_searcher.clear()
