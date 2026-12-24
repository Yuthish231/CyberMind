"""
Metadata Extractor
Automatically extracts threat-intelligence metadata from text chunks.
"""

from __future__ import annotations

import re
from typing import Any

from backend.extraction.patterns import PATTERNS, find_malware, find_threat_actors

_TACTIC_KEYWORDS = {
    "reconnaissance": "TA0043",
    "resource development": "TA0042",
    "initial access": "TA0001",
    "execution": "TA0002",
    "persistence": "TA0003",
    "privilege escalation": "TA0004",
    "defense evasion": "TA0005",
    "credential access": "TA0006",
    "discovery": "TA0007",
    "lateral movement": "TA0008",
    "collection": "TA0009",
    "command and control": "TA0011",
    "exfiltration": "TA0010",
    "impact": "TA0040",
}
_TACTIC_RE = re.compile(
    r"\b(?:" + "|".join(k.replace(" ", r"\s+") for k in _TACTIC_KEYWORDS) + r")\b", re.IGNORECASE
)


def extract_metadata(text: str, source: str = "") -> dict[str, Any]:
    """
    Extract threat-intelligence metadata from text.
    Returns dict with: cves, attack_techniques, attack_tactics,
    threat_actors, malware_families, report_source.
    """
    tactics = {" ".join(t.lower().split()) for t in _TACTIC_RE.findall(text)}
    return {
        "source": source,
        "cves": sorted({c.upper() for c in PATTERNS["CVE ID"].findall(text)}),
        "attack_techniques": sorted(set(PATTERNS["MITRE ATT&CK"].findall(text))),
        "attack_tactics": sorted(_TACTIC_KEYWORDS[t] for t in tactics),
        "threat_actors": find_threat_actors(text),
        "malware_families": find_malware(text),
        "report_source": source,
    }
