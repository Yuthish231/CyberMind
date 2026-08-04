"""
Metadata Extractor
Automatically extracts threat-intelligence metadata from text chunks.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List


# Patterns for metadata extraction
_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
_ATTACK_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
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

_THREAT_ACTORS = [
    "APT1","APT28","APT29","APT32","APT33","APT34","APT38","APT40","APT41",
    "Cozy Bear","Fancy Bear","Sandworm","Lazarus Group","Kimsuky","Equation Group",
    "DarkSide","REvil","LockBit","BlackMatter","Conti","Cl0p","ALPHV","BlackCat",
    "Scattered Spider","UNC2452","UNC4034","TA505","FIN7","FIN11",
]

_MALWARE_NAMES = [
    "Emotet","TrickBot","Qakbot","Cobalt Strike","Mimikatz","BloodHound",
    "PowerSploit","Metasploit","Ryuk","WannaCry","NotPetya","Petya","SUNBURST",
    "TEARDROP","BEACON","PlugX","AsyncRAT","RedLine","Raccoon","Vidar",
    "AgentTesla","FormBook","NanoCore","njRAT","Remcos","DarkComet",
    "ZLoader","IcedID","BazarLoader","Brute Ratel","Sliver","Havoc",
]

_ACTOR_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(a) for a in _THREAT_ACTORS) + r")\b",
    re.IGNORECASE,
)
_MALWARE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(m) for m in _MALWARE_NAMES) + r")\b",
    re.IGNORECASE,
)


def extract_metadata(text: str, source: str = "") -> Dict[str, Any]:
    """
    Extract threat-intelligence metadata from text.
    Returns dict with: cves, attack_techniques, attack_tactics,
    threat_actors, malware_families, report_source.
    """
    cves = sorted(set(_CVE_RE.findall(text)))
    techniques = sorted(set(_ATTACK_RE.findall(text)))
    actors = sorted(set(_ACTOR_RE.findall(text)))
    malware = sorted(set(_MALWARE_RE.findall(text)))

    # Detect tactics from keywords
    text_lower = text.lower()
    tactics = sorted(set(
        tactic_id
        for keyword, tactic_id in _TACTIC_KEYWORDS.items()
        if keyword in text_lower
    ))

    return {
        "source": source,
        "cves": cves,
        "attack_techniques": techniques,
        "attack_tactics": tactics,
        "threat_actors": actors,
        "malware_families": malware,
        "report_source": source,
    }
