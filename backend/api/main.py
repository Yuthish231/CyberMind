"""
CyberMind FastAPI Application
REST API for the threat intelligence platform.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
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
from backend.bootstrap import Components, build_components
from backend.config.settings import get_settings
from backend.ingestion.processor import DocumentError
from backend.services.ioc_service import IOCService


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.components = build_components()
    yield


def components(request: Request) -> Components:
    return request.app.state.components


Comps = Annotated[Components, Depends(components)]

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="CyberMind API",
    description="AI-powered Threat Intelligence Platform",
    version=get_settings().app_version,
    lifespan=lifespan,
)

# Any origin may read the API, so credentials must stay off (browsers would
# otherwise let any website act with a signed-in user's cookies).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Endpoints are plain functions: FastAPI runs them in worker threads, so a slow
# ingestion or LLM call does not block /api/health and every other request.


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health", response_model=HealthResponse)
def health(c: Comps):
    count = c.vector_store.count
    return HealthResponse(
        status="ok",
        version=c.settings.app_version,
        llm_provider=c.llm.provider_name,
        llm_model=c.llm.model_name,
        documents_indexed=len(c.vector_store.get_sources()),
        chunks_indexed=count,
        vector_store_ready=count > 0,
    )


# ── Documents ─────────────────────────────────────────────────────────────────
@app.post("/api/documents/upload", response_model=DocumentResponse)
def upload_document(file: UploadFile, c: Comps):
    filename = file.filename or "upload"
    limit_mb = c.settings.max_upload_size_mb
    if (file.size or 0) > limit_mb * 1024 * 1024:
        raise HTTPException(400, f"File too large (max {limit_mb} MB)")
    try:
        total, was_dup, stats = c.doc_service.ingest_file(file.file.read(), filename)
    except DocumentError as exc:
        raise HTTPException(400, str(exc)) from exc

    return DocumentResponse(
        filename=stats.get("source", filename),
        chunks_created=stats.get("num_chunks", 0),
        total_chunks=total,
        was_duplicate=was_dup,
        stats=stats,
    )


@app.get("/api/documents")
def list_documents(c: Comps) -> dict[str, int]:
    return c.doc_service.get_indexed_documents()


@app.delete("/api/documents")
def clear_documents(c: Comps):
    c.doc_service.clear()
    return {"status": "cleared"}


# ── Chat ──────────────────────────────────────────────────────────────────────
@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest, c: Comps):
    result = c.chat_service.chat(
        query=request.query,
        history=[turn.model_dump() for turn in request.history],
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
def extract_iocs(request: IOCRequest, c: Comps):
    if request.text and request.text.strip():
        analysis = c.ioc_service.analyze_text(request.text)
    elif request.from_all_documents:
        analysis = c.ioc_service.analyze_chunks(c.vector_store.get_all_metadata())
    else:
        raise HTTPException(400, "Provide text or set from_all_documents=true")

    return IOCResponse(
        iocs=analysis.iocs,
        total_count=IOCService.get_ioc_count(analysis.iocs),
        categories=len(analysis.iocs),
        threat_graph=analysis.threat_graph,
    )


# ── Summarization ─────────────────────────────────────────────────────────────
@app.post("/api/summary", response_model=SummaryResponse)
def summarize(request: SummaryRequest, c: Comps):
    chunks = c.vector_store.get_all_metadata()
    if not chunks:
        raise HTTPException(400, "No documents indexed")

    template = request.template or "executive_brief"
    # Checked against the known names: the template name becomes a file name.
    if template not in c.summary_service.available_templates:
        known = ", ".join(c.summary_service.available_templates)
        raise HTTPException(400, f"Unknown template. Available: {known}")

    summary, analyzed = c.summary_service.summarize(chunks, template, request.max_chunks)
    return SummaryResponse(summary=summary, chunks_analyzed=analyzed, template_used=template)


# ── Knowledge Graph ───────────────────────────────────────────────────────────
@app.get("/api/knowledge-graph")
def get_knowledge_graph(c: Comps):
    return {
        "graph": c.knowledge_graph.to_dict(),
        "stats": c.knowledge_graph.get_stats(),
    }
