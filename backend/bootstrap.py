"""
Component wiring shared by the Streamlit UI, the REST API and evaluate.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from backend.config.settings import PROMPTS_DIR, Settings, get_settings
from backend.embeddings.base import EmbeddingProtocol
from backend.embeddings.factory import create_embeddings
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.processor import DocumentProcessor
from backend.knowledge_graph.graph import KnowledgeGraph
from backend.llm.base import LLMProtocol
from backend.llm.factory import create_llm
from backend.rag.pipeline import RAGPipeline
from backend.services.chat_service import ChatService
from backend.services.document_service import DocumentService
from backend.services.ioc_service import IOCService
from backend.services.summary_service import SummaryService
from backend.summarization.summarizer import Summarizer
from backend.vectorstore.base import VectorStoreProtocol
from backend.vectorstore.factory import create_vector_store

logger = logging.getLogger(__name__)


@dataclass
class Components:
    settings: Settings
    embeddings: EmbeddingProtocol
    vector_store: VectorStoreProtocol
    llm: LLMProtocol
    knowledge_graph: KnowledgeGraph
    rag: RAGPipeline
    doc_service: DocumentService
    chat_service: ChatService
    ioc_service: IOCService
    summary_service: SummaryService


def build_components(
    settings: Settings | None = None,
    embeddings: EmbeddingProtocol | None = None,
    llm: LLMProtocol | None = None,
) -> Components:
    """Build every backend component and load what earlier runs have indexed."""
    s = settings or get_settings()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("backend").setLevel(s.log_level.upper())

    embeddings = embeddings or create_embeddings(s.embedding_model)
    vector_store = create_vector_store(
        backend=s.vectorstore_backend,
        dimension=embeddings.dimension,
        index_dir=s.vectorstore_path,
        chroma_collection=s.chroma_collection,
        embedding_model=embeddings.model_name,
    )
    if getattr(vector_store, "needs_reindex", False):
        logger.warning("Re-embedding %d stored chunks", vector_store.count)
        texts = [m["text"] for m in vector_store.get_all_metadata()]
        vector_store.reindex(embeddings.embed_documents(texts))

    llm = llm or create_llm(settings=s)
    rag = RAGPipeline(embeddings=embeddings, vector_store=vector_store, llm=llm, settings=s)
    if s.reranker_enabled:
        rag.reranker.load()

    knowledge_graph = KnowledgeGraph()
    extractor = IOCExtractor()
    doc_service = DocumentService(
        processor=DocumentProcessor(),
        chunker=SemanticChunker(
            chunk_size=s.chunk_size,
            chunk_overlap=s.chunk_overlap,
            parent_chunk_size=s.parent_chunk_size,
            child_chunk_size=s.child_chunk_size,
        ),
        embeddings=embeddings,
        vector_store=vector_store,
        knowledge_graph=knowledge_graph,
        extractor=extractor,
        settings=s,
    )
    doc_service.rebuild_knowledge_graph()

    return Components(
        settings=s,
        embeddings=embeddings,
        vector_store=vector_store,
        llm=llm,
        knowledge_graph=knowledge_graph,
        rag=rag,
        doc_service=doc_service,
        chat_service=ChatService(rag_pipeline=rag, history_limit=s.chat_history_limit),
        ioc_service=IOCService(extractor=extractor),
        summary_service=SummaryService(Summarizer(llm=llm, prompts_dir=PROMPTS_DIR)),
    )
