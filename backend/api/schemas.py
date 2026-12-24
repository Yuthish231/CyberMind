"""
Pydantic request/response schemas for the CyberMind API.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints


# ── Health ────────────────────────────────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    version: str
    llm_provider: str
    llm_model: str
    documents_indexed: int
    chunks_indexed: int
    vector_store_ready: bool


# ── Documents ─────────────────────────────────────────────────────────────────
class DocumentResponse(BaseModel):
    filename: str
    chunks_created: int
    total_chunks: int
    was_duplicate: bool
    stats: dict[str, Any] = {}


# ── Chat ──────────────────────────────────────────────────────────────────────
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    history: list[ChatTurn] = []
    top_k: int = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    confidence: float
    sources: list[dict[str, Any]] = []
    expanded_query: str = ""
    metadata: dict[str, Any] = {}


# ── IOC ───────────────────────────────────────────────────────────────────────
class IOCRequest(BaseModel):
    text: str | None = None
    from_all_documents: bool = False


class IOCResponse(BaseModel):
    iocs: dict[str, list[str]]
    total_count: int
    categories: int
    threat_graph: dict[str, Any] = {}


# ── Summary ───────────────────────────────────────────────────────────────────
class SummaryRequest(BaseModel):
    max_chunks: int = Field(default=20, ge=1, le=100)
    template: str | None = None


class SummaryResponse(BaseModel):
    summary: str
    chunks_analyzed: int
    template_used: str | None = None
