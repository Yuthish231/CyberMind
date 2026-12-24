"""
Threat Relationship Graph
Builds threat entity relationships from extracted IOCs.
"""

from __future__ import annotations

from typing import Any

# IOC category → entity type
ENTITY_TYPES = {
    "Threat Actor": "threat_actor",
    "Malware": "malware",
    "CVE ID": "cve",
    "MITRE ATT&CK": "technique",
    "IP Address": "ip",
    "Domain": "domain",
}
RELATIONS = [
    ("Threat Actor", "uses", "Malware"),
    ("Threat Actor", "exploits", "CVE ID"),
    ("Threat Actor", "employs", "MITRE ATT&CK"),
    ("Malware", "contacts", "IP Address"),
    ("Malware", "contacts", "Domain"),
]


class ThreatGraph:
    """Threat intelligence relationship graph; adding the same IOCs twice is a no-op."""

    def __init__(self) -> None:
        self._entities: dict[str, tuple[str, str]] = {}  # key → (type, label)
        self._relations: dict[tuple[str, str, str], None] = {}  # ordered set

    def build_from_iocs(self, iocs: dict[str, list[str]]) -> None:
        """Add the entities of one document and the relationships between them."""
        for category, entity_type in ENTITY_TYPES.items():
            for value in iocs.get(category, []):
                self._entities[f"{entity_type}:{value}"] = (entity_type, value)
        for source, relation, target in RELATIONS:
            for s in iocs.get(source, []):
                for t in iocs.get(target, []):
                    edge = (f"{ENTITY_TYPES[source]}:{s}", relation, f"{ENTITY_TYPES[target]}:{t}")
                    self._relations[edge] = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize for JSON/API response."""
        return {
            "nodes": [
                {"id": key, "type": entity_type, "label": label}
                for key, (entity_type, label) in self._entities.items()
            ],
            "edges": [
                {"source": s, "target": t, "relation": relation}
                for s, relation, t in self._relations
            ],
        }

    @property
    def entity_count(self) -> int:
        return len(self._entities)

    @property
    def relation_count(self) -> int:
        return len(self._relations)
