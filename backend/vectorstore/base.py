"""
VectorStore Protocol
Abstract interface for pluggable vector database backends.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class ChunkMetadata:
    """Metadata attached to every stored chunk."""

    text: str
    source: str
    chunk_id: int
    parent_chunk_id: int | None = None
    # Threat intelligence metadata
    malware_families: list[str] = field(default_factory=list)
    threat_actors: list[str] = field(default_factory=list)
    cves: list[str] = field(default_factory=list)
    attack_tactics: list[str] = field(default_factory=list)
    attack_techniques: list[str] = field(default_factory=list)
    report_source: str = ""
    publication_date: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "source": self.source,
            "chunk_id": self.chunk_id,
            "parent_chunk_id": self.parent_chunk_id,
            "malware_families": self.malware_families,
            "threat_actors": self.threat_actors,
            "cves": self.cves,
            "attack_tactics": self.attack_tactics,
            "attack_techniques": self.attack_techniques,
            "report_source": self.report_source,
            "publication_date": self.publication_date,
            **self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChunkMetadata:
        known_keys = {
            "text",
            "source",
            "chunk_id",
            "parent_chunk_id",
            "malware_families",
            "threat_actors",
            "cves",
            "attack_tactics",
            "attack_techniques",
            "report_source",
            "publication_date",
        }
        known = {k: data[k] for k in known_keys if k in data}
        extra = {k: v for k, v in data.items() if k not in known_keys}
        return cls(**known, extra=extra)


@dataclass
class SearchResult:
    """Single search result with score and metadata."""

    text: str
    source: str
    chunk_id: int
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MetadataFilter:
    """Filter for metadata-based retrieval."""

    source: str | None = None
    malware_family: str | None = None
    threat_actor: str | None = None
    cve: str | None = None
    attack_tactic: str | None = None
    attack_technique: str | None = None
    report_source: str | None = None

    def matches(self, meta: dict[str, Any]) -> bool:
        """True if a chunk's metadata satisfies every field set on this filter."""

        def contains(wanted: str | None, values: Any) -> bool:
            if not wanted:
                return True
            if isinstance(values, str):
                values = [values]
            return any(wanted.lower() in str(v).lower() for v in values or [])

        return (
            contains(self.source, meta.get("source"))
            and contains(self.malware_family, meta.get("malware_families"))
            and contains(self.threat_actor, meta.get("threat_actors"))
            and contains(self.cve, meta.get("cves"))
            and contains(self.attack_tactic, meta.get("attack_tactics"))
            and contains(self.attack_technique, meta.get("attack_techniques"))
            and contains(self.report_source, meta.get("report_source"))
        )


class VectorStoreProtocol(ABC):
    """Interface every vector store backend must implement."""

    @abstractmethod
    def add(
        self,
        texts: list[str],
        embeddings: np.ndarray,
        metadatas: list[dict[str, Any]],
    ) -> int:
        """Add embedded chunks. Returns new total count."""
        ...

    @abstractmethod
    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[SearchResult]:
        """Search by embedding vector, with optional metadata filtering."""
        ...

    @abstractmethod
    def delete(self, source: str) -> int:
        """Delete all chunks from a given source. Returns count deleted."""
        ...

    @abstractmethod
    def clear(self) -> None:
        """Remove all data."""
        ...

    @property
    @abstractmethod
    def count(self) -> int:
        """Total number of stored chunks."""
        ...

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """True if the store has data."""
        ...

    @abstractmethod
    def get_all_metadata(self) -> list[dict[str, Any]]:
        """Return all stored metadata (for IOC extraction, etc.)."""
        ...

    @abstractmethod
    def get_sources(self) -> dict[str, int]:
        """Return mapping of source → chunk count."""
        ...

    @property
    @abstractmethod
    def version(self) -> Any:
        """Changes whenever the stored chunks change (lets indexes built on top resync)."""
        ...

    @abstractmethod
    def is_document_indexed(self, doc_hash: str) -> bool:
        """True if a document with this content hash is already stored."""
        ...

    @staticmethod
    def compute_doc_hash(text: str) -> str:
        """Content hash used for duplicate detection (stored as ``doc_hash`` metadata)."""
        return hashlib.md5(text.encode("utf-8", "replace"), usedforsecurity=False).hexdigest()
