"""
Centralized IOC and Threat Intelligence Patterns
Extended from the original ner_extractor.py with additional pattern types.
"""

from __future__ import annotations

import re
from typing import Dict


# ── IOC Regex Patterns ────────────────────────────────────────────────────────
PATTERNS: Dict[str, re.Pattern] = {
    "IP Address": re.compile(
        r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}"
        r"(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
    ),
    "IPv6 Address": re.compile(
        r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b"
    ),
    "Domain": re.compile(
        r"\b(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+"
        r"(?:com|net|org|gov|edu|io|co|info|biz|ru|cn|de|uk|onion|xyz|top|cc|su)\b",
        re.IGNORECASE,
    ),
    "URL": re.compile(r"https?://[^\s\"'<>]{4,}", re.IGNORECASE),
    "Email": re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "MD5 Hash": re.compile(r"\b[0-9a-fA-F]{32}\b"),
    "SHA1 Hash": re.compile(r"\b[0-9a-fA-F]{40}\b"),
    "SHA256 Hash": re.compile(r"\b[0-9a-fA-F]{64}\b"),
    "CVE ID": re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE),
    "CWE ID": re.compile(r"\bCWE-\d{1,5}\b", re.IGNORECASE),
    "CVSS Score": re.compile(r"\bCVSS(?:\s*v?\d)?[\s:]*(\d+\.?\d*)\b", re.IGNORECASE),
    "CAPEC ID": re.compile(r"\bCAPEC-\d{1,5}\b", re.IGNORECASE),
    "MITRE ATT&CK": re.compile(r"\bT\d{4}(?:\.\d{3})?\b"),
    "MITRE Tactic": re.compile(r"\bTA\d{4}\b"),
    "Registry Key": re.compile(
        r"HKEY_[A-Z_]+(?:\\[^\s\"'<>]+)+", re.IGNORECASE
    ),
    "File Path (Windows)": re.compile(
        r"[A-Za-z]:\\(?:[^\\\/:*?\"<>|\r\n]+\\)*[^\\\/:*?\"<>|\r\n]*"
    ),
    "File Path (Unix)": re.compile(
        r"(?:^|[\s\"'])(\/(?:[^\s\/\"']+\/)*[^\s\/\"']+)", re.MULTILINE
    ),
    "Mutex": re.compile(r"\bMutex[\s:]+[\"']?([A-Za-z0-9_\-\.]+)[\"']?", re.IGNORECASE),
    "YARA Rule": re.compile(r"\brule\s+([A-Za-z_]\w+)\s*\{", re.IGNORECASE),
    "Sigma Rule": re.compile(r"\bsigma[\s/]([A-Za-z0-9_\-\.]+)", re.IGNORECASE),
    "Bitcoin Address": re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b"),
}

# ── Known Threat Actor & Malware Keyword Lists ───────────────────────────────
THREAT_ACTORS = [
    "APT1","APT28","APT29","APT32","APT33","APT34","APT38","APT40","APT41",
    "Cozy Bear","Fancy Bear","Sandworm","Lazarus Group","Kimsuky","Equation Group",
    "DarkSide","REvil","LockBit","BlackMatter","Conti","Cl0p","ALPHV","BlackCat",
    "Scattered Spider","UNC2452","UNC4034","TA505","FIN7","FIN11",
    "Turla","Wizard Spider","Carbanak","Silence Group","MuddyWater",
    "OceanLotus","Charming Kitten","Gamaredon","Nobelium","Lapsus$",
    "Vice Society","Black Basta","Royal","Akira","Play",
]

MALWARE_NAMES = [
    "Emotet","TrickBot","Qakbot","Cobalt Strike","Mimikatz","BloodHound",
    "PowerSploit","Metasploit","Ryuk","WannaCry","NotPetya","Petya","SUNBURST",
    "TEARDROP","BEACON","PlugX","AsyncRAT","RedLine","Raccoon","Vidar",
    "AgentTesla","FormBook","NanoCore","njRAT","Remcos","DarkComet",
    "ZLoader","IcedID","BazarLoader","Brute Ratel","Sliver","Havoc",
    "SmokeLoader","SystemBC","Bumblebee","PikaBot","DarkGate","Lumma",
    "Stealc","Amadey","Aurora","PrivateLoader","GuLoader",
]

ACTOR_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(a) for a in THREAT_ACTORS) + r")\b",
    re.IGNORECASE,
)
MALWARE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(m) for m in MALWARE_NAMES) + r")\b",
    re.IGNORECASE,
)
