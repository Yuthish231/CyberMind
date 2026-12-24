"""
Centralized IOC and Threat Intelligence Patterns
Single source for regexes and threat-actor / malware detection.
"""

from __future__ import annotations

import re

# ── Defanging ─────────────────────────────────────────────────────────────────
# Reports write IOCs so they cannot be clicked: hxxp://evil[.]com, 1.2.3[.]4, a[at]b[.]com
_DEFANG = [
    (re.compile(r"\bh(?:xx|\*\*)p(s?)(?=\[?:)", re.IGNORECASE), r"http\1"),
    (re.compile(r"\[:\]|\[(?=://)|(?<=://)\]|(?<=:)\](?=//)"), ":"),
    (re.compile(r"\s?(?:\[\.\]|\(\.\)|\{\.\}|\[dot\]|\(dot\))\s?", re.IGNORECASE), "."),
    (re.compile(r"\s?(?:\[@\]|\[at\]|\(at\))\s?", re.IGNORECASE), "@"),
]


def refang(text: str) -> str:
    """Turn defanged indicators back into their real form."""
    for pattern, repl in _DEFANG:
        text = pattern.sub(repl, text)
    return text


# ── IOC Regex Patterns ────────────────────────────────────────────────────────
# A pattern with a group yields that group; otherwise the whole match.
_OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
_TLD = (
    r"(?:com|net|org|gov|edu|mil|int|io|co|info|biz|ru|cn|de|uk|fr|nl|eu|us|in|ir|kp|ua|br|jp|kr"
    r"|onion|xyz|top|cc|su|pw|tk|ml|ga|cf|gq|site|online|club|shop|live|icu|app|dev|cloud|tech"
    r"|link|me|tv|ws|to)"
)
# A folder name; ".exe " inside it means the path ended and prose continued.
_FOLDER = r"(?:(?!\.\w{1,5}\s)[^\\/:*?\"<>|\r\n]){1,64}"

PATTERNS: dict[str, re.Pattern] = {
    "IP Address": re.compile(rf"(?<![\w.])(?:{_OCTET}\.){{3}}{_OCTET}(?![\w]|\.\d)"),
    "IPv6 Address": re.compile(r"(?<![\w:.])[0-9a-fA-F]{0,4}(?::[0-9a-fA-F]{0,4}){2,7}(?![\w:])"),
    "Domain": re.compile(
        rf"(?<![\w.\-])(?:[a-z0-9](?:[a-z0-9\-]{{0,61}}[a-z0-9])?\.)+{_TLD}(?![\w\-]|\.\w)",
        re.IGNORECASE,
    ),
    "URL": re.compile(r"\bhttps?://[^\s\"'<>]{4,}", re.IGNORECASE),
    # The lookbehind keeps this linear: without it every "." restarts the scan.
    "Email": re.compile(
        r"(?<![\w.%+\-])[A-Za-z0-9._%+\-]{1,64}@(?:[A-Za-z0-9\-]{1,63}\.)+[A-Za-z]{2,24}\b"
    ),
    "MD5 Hash": re.compile(r"\b[0-9a-fA-F]{32}\b"),
    "SHA1 Hash": re.compile(r"\b[0-9a-fA-F]{40}\b"),
    "SHA256 Hash": re.compile(r"\b[0-9a-fA-F]{64}\b"),
    "CVE ID": re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE),
    "CWE ID": re.compile(r"\bCWE-\d{1,5}\b", re.IGNORECASE),
    # "CVSS 10.0", "CVSS v3.1: 9.8", "CVSSv3 base score of 7.5", "CVSS:3.1/AV:N/... 9.8"
    "CVSS Score": re.compile(
        r"\bCVSS(?::[23]\.\d(?:/[A-Z]{1,3}:[A-Z])+)?(?:\s*v?[234](?:\.\d)?(?=\s*[:(\s]\D*\d))?"
        r"(?:\s+(?:base|severity))?(?:\s+(?:score|rating))?(?:\s+(?:of|is|was))?"
        r"[\s:=(]*(10(?:\.0)?|\d(?:\.\d)?)(?!\d|\.\d|/[A-Z])",
        re.IGNORECASE,
    ),
    "CAPEC ID": re.compile(r"\bCAPEC-\d{1,5}\b", re.IGNORECASE),
    "MITRE ATT&CK": re.compile(r"\bT\d{4}(?:\.\d{3})?\b"),
    "MITRE Tactic": re.compile(r"\bTA\d{4}\b"),
    "Registry Key": re.compile(
        r"\b(?:HKEY_[A-Z_]+|HKLM|HKCU|HKCR|HKU|HKCC)(?:\\[^\s\\\"'<>]+)+", re.IGNORECASE
    ),
    # Folder names may contain spaces, the final component may not (it would
    # otherwise swallow the rest of the sentence).
    "File Path (Windows)": re.compile(rf"\b[A-Za-z]:\\(?:{_FOLDER}\\)*[^\\/:*?\"<>|\s]+"),
    "File Path (Unix)": re.compile(
        r"(?:^|(?<=[\s\"'(]))/(?:bin|boot|dev|etc|home|lib|lib64|media|mnt|opt|proc|root|run|sbin"
        r"|srv|sys|tmp|usr|var|Applications|Library|System|Users)(?:/[^\s/\"'<>|]+)+",
        re.MULTILINE,
    ),
    "Mutex": re.compile(
        r"\bmutex(?:\s+(?:name|named|called))?\s*[:=]?\s*[\"']([^\"'\s]+)[\"']"
        r"|\bmutex(?:\s+name)?\s*[:=]\s*([\w\\\-.{}]+)",
        re.IGNORECASE,
    ),
    "YARA Rule": re.compile(r"\brule\s+([A-Za-z_]\w+)\s*(?::[\w\s]+)?\{", re.IGNORECASE),
    "Sigma Rule": re.compile(r"\bsigma(?:\s+rule)?\s*:\s*([\w\-.]+)", re.IGNORECASE),
    "Bitcoin Address": re.compile(
        r"\b(?:(?![13][0-9a-f]+\b)[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[ac-hj-np-z02-9]{11,71})\b"
    ),
}

# ── Known Threat Actor & Malware Keyword Lists ───────────────────────────────
THREAT_ACTORS = [
    "Cozy Bear", "Fancy Bear", "Sandworm", "Lazarus Group", "Kimsuky", "Equation Group",
    "DarkSide", "REvil", "LockBit", "BlackMatter", "Conti", "Cl0p", "ALPHV", "BlackCat",
    "Scattered Spider", "Turla", "Wizard Spider", "Carbanak", "Silence Group", "MuddyWater",
    "OceanLotus", "Charming Kitten", "Gamaredon", "Nobelium", "Lapsus$",
    "Vice Society", "Black Basta", "Volt Typhoon", "Salt Typhoon",
]  # fmt: skip

# Ransomware crews named after everyday words: only with a word that makes it clear.
_AMBIGUOUS_ACTORS = ["Play", "Royal", "Akira", "Hive", "Medusa", "Cuba"]

MALWARE_NAMES = [
    "Emotet", "TrickBot", "Qakbot", "Cobalt Strike", "Mimikatz", "BloodHound",
    "PowerSploit", "Metasploit", "Ryuk", "WannaCry", "NotPetya", "Petya", "SUNBURST",
    "TEARDROP", "PlugX", "AsyncRAT", "RedLine", "Vidar",
    "AgentTesla", "FormBook", "NanoCore", "njRAT", "Remcos", "DarkComet",
    "ZLoader", "IcedID", "BazarLoader", "Brute Ratel",
    "SmokeLoader", "SystemBC", "Bumblebee", "PikaBot", "DarkGate", "Lumma",
    "Stealc", "Amadey", "PrivateLoader", "GuLoader",
]  # fmt: skip

# Also ordinary words, so they must appear exactly as the malware is written.
_CASE_SENSITIVE_MALWARE = ["BEACON", "Raccoon Stealer", "Sliver", "Havoc", "Aurora Stealer"]

_ALIASES = {"lazarus": "Lazarus Group", "clop": "Cl0p", "agent tesla": "AgentTesla"}


def _word_list(names: list[str], flags: int = re.IGNORECASE) -> re.Pattern:
    # \b would never match after "Lapsus$"; \s+ lets names wrap over a line break.
    alternatives = "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in names)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", flags)


_ACTOR_RE = _word_list([*THREAT_ACTORS, "Lazarus", "Clop"])
_AMBIGUOUS_ACTOR_RE = re.compile(
    rf"\b({'|'.join(_AMBIGUOUS_ACTORS)})(?=\s+(?:ransomware|gang|operators?|affiliates?)\b)"
)
# Tracking designations: APT44, APT-X, APT-ShadowFox, UNC3886, FIN7, TA505, Storm-0558
_ACTOR_ID_RE = re.compile(
    r"\b(?:APT-?\d{1,3}|APT-[A-Z]\w*|UNC\d{3,5}|FIN\d{1,2}|TA\d{3}|Storm-\d{4})\b"
)
_MALWARE_RE = _word_list([*MALWARE_NAMES, "Agent Tesla"])
_MALWARE_CASE_RE = _word_list(_CASE_SENSITIVE_MALWARE, flags=0)
# New families follow naming habits: BlackGuard Ransomware, ViperRAT, DarkLoader
_CAMEL = r"[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*"
_MALWARE_NAMING_RE = re.compile(
    rf"\b({_CAMEL})(?=[ \t]+(?:[Rr]ansomware|[Mm]alware|[Bb]ackdoor|[Tt]rojan|[Ss]tealer|[Ll]oader)\b)"
    r"|\b([A-Z][a-z0-9]+(?:RAT|Loader|Stealer|Locker|Wiper))\b"
)
_NOT_MALWARE = {"bitlocker", "applocker", "virustotal", "powershell"}

# "Threat Actor: NightVenom" / IOC-table rows such as "Malware MedLock Ransomware".
_NAME = r"[A-Z][\w\-$]*(?:[ \t]+[A-Z][\w\-$]*){0,2}"
_ACTOR_LABEL_RE = re.compile(
    rf"\bThreat Actor(?:[ \t]+(?:Name|Group))?[ \t]*:[ \t]*({_NAME})"
    rf"|^[\-•*\s]*Threat Actor[ \t]+({_NAME})[ \t]*$",
    re.MULTILINE,
)
_MALWARE_LABEL_RE = re.compile(
    rf"\bMalware(?:[ \t]+(?:Name|Family))?[ \t]*:[ \t]*({_NAME})"
    rf"|^[\-•*\s]*Malware(?:[ \t]+(?:Name|Family))?[ \t]+({_NAME})[ \t]*$",
    re.MULTILINE,
)
_HEADING_WORDS = {
    "activity", "analysis", "attribution", "campaign", "capabilities", "delivery", "description",
    "details", "executed", "families", "family", "group", "groups", "infrastructure", "name",
    "none", "overview", "profile", "sample", "samples", "summary", "type", "unknown", "value",
}  # fmt: skip


def _unique(names: list[str], known: list[str]) -> list[str]:
    """Collapse spelling variants, preferring the canonical (or first seen) form."""
    canonical = {n.lower(): n for n in known} | _ALIASES
    out: dict[str, str] = {}
    for name in names:
        name = " ".join(name.split())
        name = canonical.get(name.lower(), name)
        out.setdefault(name.lower(), name)
    return sorted(out.values())


def _labelled(pattern: re.Pattern, text: str) -> list[str]:
    names = ["".join(groups).strip() for groups in pattern.findall(text)]
    return [n for n in names if n and n.split()[0].lower() not in _HEADING_WORDS]


def find_threat_actors(text: str) -> list[str]:
    """Known groups, tracking IDs (APT44, UNC3886) and explicitly labelled actors."""
    return _unique(
        _ACTOR_RE.findall(text)
        + _AMBIGUOUS_ACTOR_RE.findall(text)
        + _ACTOR_ID_RE.findall(text)
        + _labelled(_ACTOR_LABEL_RE, text),
        [*THREAT_ACTORS, *_AMBIGUOUS_ACTORS],
    )


def find_malware(text: str) -> list[str]:
    """Known families, names that follow malware conventions and labelled malware."""
    named = ["".join(groups) for groups in _MALWARE_NAMING_RE.findall(text)]
    labelled = [
        # "BlackGuard Ransomware v4" and "BlackGuard" are the same family
        re.sub(r"\s+(?:Ransomware|Malware|Trojan|Backdoor)\b.*", "", n)
        for n in _labelled(_MALWARE_LABEL_RE, text)
    ]
    actors = {a.lower() for a in THREAT_ACTORS}
    return _unique(
        _MALWARE_RE.findall(text)
        + _MALWARE_CASE_RE.findall(text)
        + [n for n in named if n.lower() not in _NOT_MALWARE | actors]
        + labelled,
        [*MALWARE_NAMES, *_CASE_SENSITIVE_MALWARE],
    )
