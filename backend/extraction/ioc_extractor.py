"""
IOC Extractor
Regex + optional spaCy NER extraction of Indicators of Compromise.
"""

from __future__ import annotations

import ipaddress
import logging
from collections import defaultdict
from functools import lru_cache
from typing import Any

from backend.extraction.patterns import PATTERNS, find_malware, find_threat_actors, refang

logger = logging.getLogger(__name__)

# Case does not matter for these, so "cve-2021-1" and "CVE-2021-1" are one indicator.
_UPPER = {"CVE ID", "CWE ID", "CAPEC ID"}
_LOWER = {"Domain", "Email", "MD5 Hash", "SHA1 Hash", "SHA256 Hash", "IPv6 Address"}

# Table labels and technical acronyms the NER model mistakes for organisations.
_NER_NOISE = set(
    [
        "ip",
        "address",
        "domain",
        "url",
        "malware",
        "file",
        "hash",
        "threat",
        "actor",
        "utc",
        "mfa",
        "pdf",
        "dll",
        "dns",
        "rdp",
        "vpn",
        "smb",
        "wmi",
        "sftp",
        "ioc",
        "iocs",
        "ttp",
        "ttps",
        "apt",
        "rce",
        "c2",
        "http",
        "https",
        "ssl",
        "tls",
        "siem",
        "edr",
        "soc",
        "cve",
        "cvss",
        "md5",
        "sha1",
        "sha256",
        "mitre",
        "critical",
        "high",
        "medium",
        "low",
        "deployed",
        "compromise",
        "admin",
    ]
)


@lru_cache(maxsize=1)
def _load_spacy() -> Any:
    """Load the NER model once per process (None when it is not installed)."""
    try:
        import spacy

        return spacy.load(
            "en_core_web_sm", disable=["tagger", "parser", "attribute_ruler", "lemmatizer"]
        )
    except (ImportError, OSError) as exc:
        logger.info("spaCy NER disabled: %s", exc)
        return None


class IOCExtractor:
    """Extract Indicators of Compromise from text."""

    def extract(self, text: str) -> dict[str, list[str]]:
        """Extract IOCs from text. Returns dict: ioc_type → sorted unique values."""
        text = refang(text)
        results: dict[str, set[str]] = defaultdict(set)

        for label, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                value = next((g for g in match.groups() if g), match.group())
                value = self._clean(label, value)
                if value:
                    results[label].add(value)

        results["Threat Actor"].update(find_threat_actors(text))
        results["Malware"].update(find_malware(text))
        self._spacy_extract(text, results)

        return {k: sorted(v) for k, v in results.items() if v}

    def extract_from_chunks(self, chunks: list[dict[str, Any]]) -> dict[str, list[str]]:
        """Aggregate IOC extraction across multiple document chunks."""
        combined: dict[str, set[str]] = defaultdict(set)
        for chunk in chunks:
            for ioc_type, values in self.extract(chunk.get("text", "")).items():
                combined[ioc_type].update(values)
        return {k: sorted(v) for k, v in combined.items()}

    @staticmethod
    def _clean(label: str, value: str) -> str:
        """Normalise a match; returns "" when it is not a real indicator."""
        if label in {"URL", "Registry Key"} or label.startswith("File Path"):
            value = value.rstrip(".,;:!?")
            # "(see http://evil.com/x)" — drop a bracket the value never opened
            for opening, closing in ("()", "[]", "{}"):
                while value.endswith(closing) and value.count(closing) > value.count(opening):
                    value = value[:-1].rstrip(".,;:!?")
        elif label == "IPv6 Address":
            try:
                ip = ipaddress.IPv6Address(value)
            except ValueError:
                return ""
            if ip.is_unspecified:
                return ""
        if label in _UPPER:
            return value.upper()
        if label in _LOWER:
            return value.lower()
        return value

    @staticmethod
    def _spacy_extract(text: str, results: dict[str, set[str]]) -> None:
        nlp = _load_spacy()
        if nlp is None:
            return
        known = {v.lower() for values in results.values() for v in values}
        for ent in nlp(text[:50_000]).ents:
            name = " ".join(ent.text.split()).strip(" -|:;,.()[]•")
            # Indicators and table fragments are not organisations, people or places
            if (
                ent.label_ in {"ORG", "PERSON", "GPE"}
                and len(name) > 2
                and "\n" not in ent.text
                and " - " not in name
                and not any(c.isdigit() or c in "/\\_|:&@" for c in name)
                and name.lower() not in known
                and not _NER_NOISE.intersection(name.lower().split())
            ):
                results[f"NER:{ent.label_}"].add(name)

    @staticmethod
    def get_ioc_count(iocs: dict[str, list[str]]) -> int:
        """Indicators only: "NER:" categories are names mentioned, not indicators."""
        return sum(len(v) for k, v in iocs.items() if not k.startswith("NER:"))

    @staticmethod
    def to_flat_list(iocs: dict[str, list[str]]) -> list[dict[str, str]]:
        return [{"type": t, "value": v} for t, values in iocs.items() for v in values]
