"""
Threat Relationship Graph
Builds threat entity relationships from extracted IOCs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ThreatEntity:
    """A node in the threat graph."""

    entity_type: str  # "threat_actor", "malware", "cve", "technique", "ip", "domain"
    value: str
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        self.metadata = self.metadata or {}

    @property
    def key(self) -> str:
        return f"{self.entity_type}:{self.value}"


@dataclass
class ThreatRelation:
    """An edge in the threat graph."""

    source: ThreatEntity
    relation: str  # "uses", "exploits", "contacts", "downloads", "delivers"
    target: ThreatEntity
    confidence: float = 1.0


class ThreatGraph:
    """Build and query threat intelligence relationship graph."""

    def __init__(self):
        self._entities: Dict[str, ThreatEntity] = {}
        self._relations: List[ThreatRelation] = []

    def add_entity(self, entity: ThreatEntity) -> None:
        self._entities[entity.key] = entity

    def add_relation(self, relation: ThreatRelation) -> None:
        self.add_entity(relation.source)
        self.add_entity(relation.target)
        self._relations.append(relation)

    def build_from_iocs(self, iocs: Dict[str, List[str]], source: str = "") -> None:
        """Automatically build relationships from extracted IOCs."""
        actors = iocs.get("Threat Actor", [])
        malware = iocs.get("Malware", [])
        cves = iocs.get("CVE ID", [])
        techniques = iocs.get("MITRE ATT&CK", [])
        ips = iocs.get("IP Address", [])
        domains = iocs.get("Domain", [])

        # Actor → uses → Malware
        for actor in actors:
            actor_entity = ThreatEntity("threat_actor", actor)
            for mal in malware:
                mal_entity = ThreatEntity("malware", mal)
                self.add_relation(ThreatRelation(actor_entity, "uses", mal_entity))

            # Actor → exploits → CVE
            for cve in cves:
                cve_entity = ThreatEntity("cve", cve)
                self.add_relation(ThreatRelation(actor_entity, "exploits", cve_entity))

            # Actor → employs → Technique
            for tech in techniques:
                tech_entity = ThreatEntity("technique", tech)
                self.add_relation(ThreatRelation(actor_entity, "employs", tech_entity))

        # Malware → contacts → IP/Domain
        for mal in malware:
            mal_entity = ThreatEntity("malware", mal)
            for ip in ips:
                ip_entity = ThreatEntity("ip", ip)
                self.add_relation(ThreatRelation(mal_entity, "contacts", ip_entity))
            for domain in domains:
                domain_entity = ThreatEntity("domain", domain)
                self.add_relation(ThreatRelation(mal_entity, "contacts", domain_entity))

    def get_neighbors(self, entity_key: str) -> List[Tuple[str, ThreatEntity]]:
        """Get all entities connected to a given entity."""
        neighbors = []
        for rel in self._relations:
            if rel.source.key == entity_key:
                neighbors.append((rel.relation, rel.target))
            elif rel.target.key == entity_key:
                neighbors.append((f"inv_{rel.relation}", rel.source))
        return neighbors

    def to_networkx(self):
        """Convert to NetworkX graph for visualization."""
        try:
            import networkx as nx
            G = nx.DiGraph()
            for entity in self._entities.values():
                G.add_node(entity.key, entity_type=entity.entity_type, label=entity.value)
            for rel in self._relations:
                G.add_edge(rel.source.key, rel.target.key, relation=rel.relation)
            return G
        except ImportError:
            print("[ThreatGraph] networkx not installed")
            return None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize for JSON/API response."""
        return {
            "nodes": [
                {"id": e.key, "type": e.entity_type, "label": e.value}
                for e in self._entities.values()
            ],
            "edges": [
                {
                    "source": r.source.key,
                    "target": r.target.key,
                    "relation": r.relation,
                    "confidence": r.confidence,
                }
                for r in self._relations
            ],
        }

    @property
    def entity_count(self) -> int:
        return len(self._entities)

    @property
    def relation_count(self) -> int:
        return len(self._relations)
