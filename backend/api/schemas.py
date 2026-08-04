"""
Pydantic request/response schemas for the CyberMind API.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Health ────────────────────────────────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    version: str
    llm_provider: str
    llm_model: str
    documents_indexed: int
    vector_store_ready: bool


# ── Documents ─────────────────────────────────────────────────────────────────
class DocumentResponse(BaseModel):
    filename: str
    chunks_created: int
    total_chunks: int
    was_duplicate: bool
    stats: Dict[str, Any] = {}


# ── Chat ──────────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    query: str
    history: List[Dict[str, str]] = []
    top_k: int = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    confidence: float
    sources: List[Dict[str, Any]] = []
    expanded_query: str = ""
    metadata: Dict[str, Any] = {}


# ── IOC ───────────────────────────────────────────────────────────────────────
class IOCRequest(BaseModel):
    text: Optional[str] = None
    from_all_documents: bool = False


class IOCResponse(BaseModel):
    iocs: Dict[str, List[str]]
    total_count: int
    categories: int
    threat_graph: Dict[str, Any] = {}


# ── Summary ───────────────────────────────────────────────────────────────────
class SummaryRequest(BaseModel):
    max_chunks: int = Field(default=20, ge=1, le=100)
    template: Optional[str] = None


class SummaryResponse(BaseModel):
    summary: str
    chunks_analyzed: int
    template_used: Optional[str] = None
