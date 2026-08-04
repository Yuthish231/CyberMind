"""
CyberMind FastAPI Application
REST API for the threat intelligence platform.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.api.schemas import (
    ChatRequest,
    ChatResponse,
    DocumentResponse,
    HealthResponse,
    IOCRequest,
    IOCResponse,
    SummaryRequest,
    SummaryResponse,
)
from backend.config.settings import PROMPTS_DIR, get_settings
from backend.embeddings.factory import create_embeddings
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.processor import DocumentProcessor
from backend.knowledge_graph.graph import KnowledgeGraph
from backend.llm.factory import create_llm
from backend.rag.pipeline import RAGPipeline
from backend.services.chat_service import ChatService
from backend.services.document_service import DocumentService
from backend.services.ioc_service import IOCService
from backend.services.summary_service import SummaryService
from backend.summarization.summarizer import Summarizer
from backend.vectorstore.factory import create_vector_store


# ── Globals ───────────────────────────────────────────────────────────────────
_components: dict = {}


def _init_components() -> dict:
    """Initialize all backend components."""
    s = get_settings()

    embeddings = create_embeddings(s.embedding_model)
    vector_store = create_vector_store(
        backend=s.vectorstore_backend,
        dimension=embeddings.dimension,
        index_dir=s.vectorstore_path,
    )
    llm = create_llm(settings=s)
    knowledge_graph = KnowledgeGraph()

    rag = RAGPipeline(embeddings=embeddings, vector_store=vector_store, llm=llm, settings=s)

    processor = DocumentProcessor()
    chunker = SemanticChunker(
        chunk_size=s.chunk_size,
        chunk_overlap=s.chunk_overlap,
        parent_chunk_size=s.parent_chunk_size,
        child_chunk_size=s.child_chunk_size,
    )

    doc_service = DocumentService(
        processor=processor,
        chunker=chunker,
        embeddings=embeddings,
        vector_store=vector_store,
        knowledge_graph=knowledge_graph,
        hybrid_searcher=rag.hybrid_searcher,
        settings=s,
    )

    chat_service = ChatService(rag_pipeline=rag, history_limit=s.chat_history_limit)
    ioc_service = IOCService(extractor=IOCExtractor(), knowledge_graph=knowledge_graph)
    summary_service = SummaryService(
        summarizer=Summarizer(llm=llm, prompts_dir=PROMPTS_DIR)
    )

    return {
        "embeddings": embeddings,
        "vector_store": vector_store,
        "llm": llm,
        "knowledge_graph": knowledge_graph,
        "doc_service": doc_service,
        "chat_service": chat_service,
        "ioc_service": ioc_service,
        "summary_service": summary_service,
        "settings": s,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _components
    _components = _init_components()
    yield
    _components.clear()


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="CyberMind API",
    description="AI-powered Threat Intelligence Platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health", response_model=HealthResponse)
async def health():
    vs = _components.get("vector_store")
    llm = _components.get("llm")
    return HealthResponse(
        status="ok",
        version="2.0.0",
        llm_provider=llm.provider_name if llm else "none",
        llm_model=llm.model_name if llm else "none",
        documents_indexed=vs.count if vs else 0,
        vector_store_ready=vs.is_ready if vs else False,
    )


# ── Documents ─────────────────────────────────────────────────────────────────
@app.post("/api/documents/upload", response_model=DocumentResponse)
async def upload_document(file: UploadFile = File(...)):
    s = _components["settings"]
    if file.filename:
        ext = Path(file.filename).suffix.lower()
        if ext not in s.allowed_extensions:
            raise HTTPException(400, f"Unsupported file type: {ext}")

    content = await file.read()
    if len(content) > s.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(400, f"File too large (max {s.max_upload_size_mb}MB)")

    doc_service: DocumentService = _components["doc_service"]
    total, was_dup, stats = doc_service.ingest_file(content, file.filename or "upload")

    return DocumentResponse(
        filename=file.filename or "upload",
        chunks_created=stats.get("num_chunks", 0),
        total_chunks=total,
        was_duplicate=was_dup,
        stats=stats,
    )


@app.get("/api/documents")
async def list_documents():
    doc_service: DocumentService = _components["doc_service"]
    return doc_service.get_indexed_documents()


@app.delete("/api/documents")
async def clear_documents():
    doc_service: DocumentService = _components["doc_service"]
    doc_service.clear()
    return {"status": "cleared"}


# ── Chat ──────────────────────────────────────────────────────────────────────
@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    chat_service: ChatService = _components["chat_service"]
    result = chat_service.chat(
        query=request.query,
        history=request.history,
        top_k=request.top_k,
    )
    return ChatResponse(
        answer=result.answer,
        confidence=result.confidence,
        sources=[
            {"source": s.source, "chunk_id": s.chunk_id, "score": s.score, "text": s.text[:300]}
            for s in result.reranked_sources
        ],
        expanded_query=result.expanded_query,
        metadata=result.metadata,
    )


# ── IOC Extraction ────────────────────────────────────────────────────────────
@app.post("/api/ioc/extract", response_model=IOCResponse)
async def extract_iocs(request: IOCRequest):
    ioc_service: IOCService = _components["ioc_service"]

    if request.text:
        iocs = ioc_service.extract_from_text(request.text)
    elif request.from_all_documents:
        vs = _components["vector_store"]
        iocs = ioc_service.extract_from_chunks(vs.get_all_metadata())
    else:
        raise HTTPException(400, "Provide text or set from_all_documents=true")

    return IOCResponse(
        iocs=iocs,
        total_count=IOCService.get_ioc_count(iocs),
        categories=len(iocs),
        threat_graph=ioc_service.get_threat_graph(),
    )


# ── Summarization ─────────────────────────────────────────────────────────────
@app.post("/api/summary", response_model=SummaryResponse)
async def summarize(request: SummaryRequest):
    vs = _components["vector_store"]
    summary_service: SummaryService = _components["summary_service"]

    if not vs.is_ready:
        raise HTTPException(400, "No documents indexed")

    chunks = vs.get_all_metadata()
    if request.template:
        text = summary_service.summarize_with_template(
            chunks, request.template, request.max_chunks
        )
    else:
        text = summary_service.summarize_chunks(chunks, request.max_chunks)

    return SummaryResponse(
        summary=text,
        chunks_analyzed=min(len(chunks), request.max_chunks),
        template_used=request.template,
    )


# ── Knowledge Graph ───────────────────────────────────────────────────────────
@app.get("/api/knowledge-graph")
async def get_knowledge_graph():
    kg: KnowledgeGraph = _components["knowledge_graph"]
    return {
        "graph": kg.to_dict(),
        "stats": kg.get_stats(),
    }
