"""
Knowledge Graph — NetworkX-based Threat Intelligence Graph
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


class KnowledgeGraph:
    """
    Threat Intelligence Knowledge Graph built on NetworkX.
    Nodes: Malware, ThreatActor, CVE, Tool, Infrastructure, Campaign, Technique.
    """

    NODE_TYPES = {"malware", "threat_actor", "cve", "tool", "infrastructure", "campaign", "technique"}

    def __init__(self):
        self._graph = None
        self._init_graph()

    def _init_graph(self):
        try:
            import networkx as nx
            self._graph = nx.DiGraph()
        except ImportError:
            print("[KnowledgeGraph] networkx not installed. pip install networkx")

    def add_node(self, node_id: str, node_type: str, **attrs) -> None:
        if self._graph is None:
            return
        self._graph.add_node(node_id, node_type=node_type, **attrs)

    def add_edge(self, source: str, target: str, relation: str, **attrs) -> None:
        if self._graph is None:
            return
        self._graph.add_edge(source, target, relation=relation, **attrs)

    def add_from_iocs(self, iocs: Dict[str, List[str]], source_doc: str = "") -> None:
        """Auto-populate graph from extracted IOCs."""
        for actor in iocs.get("Threat Actor", []):
            self.add_node(f"actor:{actor}", "threat_actor", label=actor, source=source_doc)

        for mal in iocs.get("Malware", []):
            self.add_node(f"malware:{mal}", "malware", label=mal, source=source_doc)

        for cve in iocs.get("CVE ID", []):
            self.add_node(f"cve:{cve}", "cve", label=cve, source=source_doc)

        for tech in iocs.get("MITRE ATT&CK", []):
            self.add_node(f"technique:{tech}", "technique", label=tech, source=source_doc)

        for ip in iocs.get("IP Address", []):
            self.add_node(f"infra:{ip}", "infrastructure", label=ip, source=source_doc)

        for domain in iocs.get("Domain", []):
            self.add_node(f"infra:{domain}", "infrastructure", label=domain, source=source_doc)

        # Build relationships
        actors = iocs.get("Threat Actor", [])
        malwares = iocs.get("Malware", [])
        cves = iocs.get("CVE ID", [])
        techniques = iocs.get("MITRE ATT&CK", [])
        ips = iocs.get("IP Address", [])
        domains = iocs.get("Domain", [])

        for actor in actors:
            for mal in malwares:
                self.add_edge(f"actor:{actor}", f"malware:{mal}", "uses")
            for cve in cves:
                self.add_edge(f"actor:{actor}", f"cve:{cve}", "exploits")
            for tech in techniques:
                self.add_edge(f"actor:{actor}", f"technique:{tech}", "employs")

        for mal in malwares:
            for ip in ips:
                self.add_edge(f"malware:{mal}", f"infra:{ip}", "contacts")
            for domain in domains:
                self.add_edge(f"malware:{mal}", f"infra:{domain}", "contacts")

    def get_neighbors(self, node_id: str) -> List[Dict[str, Any]]:
        if self._graph is None or node_id not in self._graph:
            return []
        neighbors = []
        for _, target, data in self._graph.out_edges(node_id, data=True):
            neighbors.append({
                "target": target,
                "relation": data.get("relation", "related"),
                **self._graph.nodes[target],
            })
        for source, _, data in self._graph.in_edges(node_id, data=True):
            neighbors.append({
                "source": source,
                "relation": data.get("relation", "related"),
                **self._graph.nodes[source],
            })
        return neighbors

    def search_nodes(self, query: str, node_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._graph is None:
            return []
        results = []
        for node_id, attrs in self._graph.nodes(data=True):
            if node_type and attrs.get("node_type") != node_type:
                continue
            label = attrs.get("label", node_id)
            if query.lower() in label.lower() or query.lower() in node_id.lower():
                results.append({"id": node_id, **attrs})
        return results

    def to_dict(self) -> Dict[str, Any]:
        if self._graph is None:
            return {"nodes": [], "edges": []}
        nodes = [{"id": n, **d} for n, d in self._graph.nodes(data=True)]
        edges = [
            {"source": u, "target": v, **d}
            for u, v, d in self._graph.edges(data=True)
        ]
        return {"nodes": nodes, "edges": edges}

    @property
    def node_count(self) -> int:
        return self._graph.number_of_nodes() if self._graph else 0

    @property
    def edge_count(self) -> int:
        return self._graph.number_of_edges() if self._graph else 0

    def get_stats(self) -> Dict[str, Any]:
        if self._graph is None:
            return {}
        type_counts: Dict[str, int] = {}
        for _, attrs in self._graph.nodes(data=True):
            t = attrs.get("node_type", "unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
        return {
            "total_nodes": self.node_count,
            "total_edges": self.edge_count,
            "node_types": type_counts,
        }
