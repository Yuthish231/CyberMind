"""
IOC Service — Orchestrates IOC extraction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.extraction.ioc_extractor import IOCExtractor
from backend.extraction.threat_graph import ThreatGraph


@dataclass
class IOCAnalysis:
    """Extracted indicators plus the relationships between them."""

    iocs: dict[str, list[str]] = field(default_factory=dict)
    threat_graph: dict[str, Any] = field(default_factory=dict)


class IOCService:
    """High-level IOC extraction orchestration. Holds no state between calls."""

    def __init__(self, extractor: IOCExtractor):
        self.extractor = extractor

    def analyze_text(self, text: str) -> IOCAnalysis:
        return self._analyze([[{"text": text}]])

    def analyze_chunks(self, chunks: list[dict[str, Any]]) -> IOCAnalysis:
        by_source: dict[str, list[dict[str, Any]]] = {}
        for chunk in chunks:
            by_source.setdefault(chunk.get("source", "unknown"), []).append(chunk)
        return self._analyze(list(by_source.values()))

    def _analyze(self, documents: list[list[dict[str, Any]]]) -> IOCAnalysis:
        """Relationships are drawn within a document, never across unrelated reports."""
        graph = ThreatGraph()
        combined: dict[str, set[str]] = {}
        for chunks in documents:
            iocs = self.extractor.extract_from_chunks(chunks)
            graph.build_from_iocs(iocs)
            for ioc_type, values in iocs.items():
                combined.setdefault(ioc_type, set()).update(values)
        return IOCAnalysis({k: sorted(v) for k, v in combined.items()}, graph.to_dict())

    @staticmethod
    def get_ioc_count(iocs: dict[str, list[str]]) -> int:
        return IOCExtractor.get_ioc_count(iocs)

    @staticmethod
    def to_flat_list(iocs: dict[str, list[str]]) -> list[dict[str, str]]:
        return IOCExtractor.to_flat_list(iocs)
