"""
VectorStore Protocol
Abstract interface for pluggable vector database backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class ChunkMetadata:
    """Metadata attached to every stored chunk."""

    text: str
    source: str
    chunk_id: int
    parent_chunk_id: Optional[int] = None
    # Threat intelligence metadata
    malware_families: list[str] = field(default_factory=list)
    threat_actors: list[str] = field(default_factory=list)
    cves: list[str] = field(default_factory=list)
    attack_tactics: list[str] = field(default_factory=list)
    attack_techniques: list[str] = field(default_factory=list)
    report_source: str = ""
    publication_date: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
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
    def from_dict(cls, data: Dict[str, Any]) -> "ChunkMetadata":
        known_keys = {
            "text", "source", "chunk_id", "parent_chunk_id",
            "malware_families", "threat_actors", "cves",
            "attack_tactics", "attack_techniques", "report_source",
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
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MetadataFilter:
    """Filter for metadata-based retrieval."""

    source: Optional[str] = None
    malware_family: Optional[str] = None
    threat_actor: Optional[str] = None
    cve: Optional[str] = None
    attack_tactic: Optional[str] = None
    attack_technique: Optional[str] = None
    report_source: Optional[str] = None


class VectorStoreProtocol(ABC):
    """Interface every vector store backend must implement."""

    @abstractmethod
    def add(
        self,
        texts: List[str],
        embeddings: np.ndarray,
        metadatas: List[Dict[str, Any]],
    ) -> int:
        """Add embedded chunks. Returns new total count."""
        ...

    @abstractmethod
    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> List[SearchResult]:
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
    def get_all_metadata(self) -> List[Dict[str, Any]]:
        """Return all stored metadata (for IOC extraction, etc.)."""
        ...

    @abstractmethod
    def get_sources(self) -> Dict[str, int]:
        """Return mapping of source → chunk count."""
        ...
