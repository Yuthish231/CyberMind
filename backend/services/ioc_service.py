"""
IOC Service — Orchestrates IOC extraction.
"""

from __future__ import annotations

from typing import Any, Dict, List

from backend.extraction.ioc_extractor import IOCExtractor
from backend.extraction.threat_graph import ThreatGraph
from backend.knowledge_graph.graph import KnowledgeGraph


class IOCService:
    """High-level IOC extraction orchestration."""

    def __init__(
        self,
        extractor: IOCExtractor,
        knowledge_graph: KnowledgeGraph | None = None,
    ):
        self.extractor = extractor
        self.knowledge_graph = knowledge_graph
        self.threat_graph = ThreatGraph()

    def extract_from_text(self, text: str) -> Dict[str, List[str]]:
        iocs = self.extractor.extract(text)
        if iocs:
            self.threat_graph.build_from_iocs(iocs)
            if self.knowledge_graph:
                self.knowledge_graph.add_from_iocs(iocs)
        return iocs

    def extract_from_chunks(self, chunks: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        iocs = self.extractor.extract_from_chunks(chunks)
        if iocs:
            self.threat_graph.build_from_iocs(iocs)
            if self.knowledge_graph:
                self.knowledge_graph.add_from_iocs(iocs)
        return iocs

    def get_threat_graph(self) -> Dict[str, Any]:
        return self.threat_graph.to_dict()

    @staticmethod
    def get_ioc_count(iocs: Dict[str, List[str]]) -> int:
        return sum(len(v) for v in iocs.values())

    @staticmethod
    def to_flat_list(iocs: Dict[str, List[str]]) -> List[Dict[str, str]]:
        rows = []
        for ioc_type, values in iocs.items():
            for val in values:
                rows.append({"type": ioc_type, "value": val})
        return rows
