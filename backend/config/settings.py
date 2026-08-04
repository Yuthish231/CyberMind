"""
CyberMind Configuration — Pydantic Settings
All application config in one place, overridable via .env or environment variables.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings


# ── Project paths ─────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # cybermind/
DATA_DIR = PROJECT_ROOT / "data"
INDEX_DIR = DATA_DIR / "faiss_index"
PROMPTS_DIR = PROJECT_ROOT / "prompts"


class Settings(BaseSettings):
    """Central configuration — reads from .env, env vars, or defaults."""

    # ── General ───────────────────────────────────────────────────────────────
    app_name: str = "CyberMind"
    app_version: str = "2.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # ── Embedding ─────────────────────────────────────────────────────────────
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Sentence-transformer model name. Options: all-MiniLM-L6-v2, "
        "BAAI/bge-small-en-v1.5, BAAI/bge-base-en-v1.5, "
        "nomic-ai/nomic-embed-text-v1.5, intfloat/e5-small-v2, "
        "hkunlp/instructor-xl",
    )
    embedding_dimension: int = 384
    embedding_cache_enabled: bool = True

    # ── Vector Store ──────────────────────────────────────────────────────────
    vectorstore_backend: Literal["faiss", "chroma"] = "faiss"
    vectorstore_path: str = str(INDEX_DIR)
    chroma_collection: str = "cybermind"
    search_top_k: int = 10

    # ── Re-ranker ─────────────────────────────────────────────────────────────
    reranker_enabled: bool = True
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    reranker_top_k: int = 5

    # ── Chunking ──────────────────────────────────────────────────────────────
    chunk_size: int = 1500
    chunk_overlap: int = 200
    parent_chunk_size: int = 4000
    child_chunk_size: int = 500

    # ── LLM ───────────────────────────────────────────────────────────────────
    llm_provider: Literal[
        "ollama", "openrouter", "openai", "anthropic", "gemini", "huggingface", "auto"
    ] = "auto"
    llm_model: str = "mistral"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096
    llm_timeout: int = 180

    # ── Ollama ────────────────────────────────────────────────────────────────
    ollama_url: str = "http://localhost:11434"

    # ── OpenRouter ────────────────────────────────────────────────────────────
    openrouter_api_key: str = ""
    openrouter_model: str = "minimax/minimax-m2.5"

    # ── OpenAI ────────────────────────────────────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # ── Anthropic ─────────────────────────────────────────────────────────────
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"

    # ── Gemini ────────────────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # ── RAG Pipeline ──────────────────────────────────────────────────────────
    hybrid_search_enabled: bool = True
    bm25_weight: float = 0.3
    dense_weight: float = 0.7
    query_expansion_enabled: bool = True
    context_compression_enabled: bool = False
    multi_query_enabled: bool = False

    # ── Chat ──────────────────────────────────────────────────────────────────
    chat_history_limit: int = 20
    citation_required: bool = True
    confidence_threshold: float = 0.3

    # ── Security ──────────────────────────────────────────────────────────────
    max_upload_size_mb: int = 50
    allowed_extensions: list[str] = [".pdf", ".txt", ".md"]
    rate_limit_rpm: int = 60

    # ── API ────────────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    model_config = {
        "env_prefix": "CYBERMIND_",
        "env_file": str(PROJECT_ROOT / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    """Return cached singleton settings instance."""
    return Settings()
