"""
IOC Extractor — Refactored from utils/ner_extractor.py
Extended with additional IOC types and structured output.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, List

from backend.extraction.patterns import (
    ACTOR_RE,
    MALWARE_RE,
    PATTERNS,
)


class IOCExtractor:
    """Extract Indicators of Compromise from text."""

    def extract(self, text: str) -> Dict[str, List[str]]:
        """Extract IOCs from text. Returns dict: ioc_type → sorted unique values."""
        results: Dict[str, List[str]] = defaultdict(list)

        # Regex-based extraction
        for label, pattern in PATTERNS.items():
            try:
                matches = pattern.findall(text)
                if matches:
                    flat = [m[0] if isinstance(m, tuple) else m for m in matches]
                    results[label].extend(flat)
            except Exception:
                continue

        # Keyword-based threat actors & malware
        actors = ACTOR_RE.findall(text)
        malware = MALWARE_RE.findall(text)
        if actors:
            results["Threat Actor"].extend(actors)
        if malware:
            results["Malware"].extend(malware)

        # Optional spaCy NER
        self._spacy_extract(text, results)

        # Deduplicate & sort
        return {k: sorted(set(v)) for k, v in results.items() if v}

    def extract_from_chunks(self, chunks: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Aggregate IOC extraction across multiple document chunks."""
        combined: Dict[str, List[str]] = defaultdict(list)
        for chunk in chunks:
            text = chunk.get("text", "")
            if not text:
                continue
            result = self.extract(text)
            for ioc_type, values in result.items():
                combined[ioc_type].extend(values)
        return {k: sorted(set(v)) for k, v in combined.items() if v}

    @staticmethod
    def _spacy_extract(text: str, results: Dict[str, List[str]]) -> None:
        try:
            import spacy
            try:
                nlp = spacy.load("en_core_web_sm")
                doc = nlp(text[:50_000])
                for ent in doc.ents:
                    if ent.label_ in {"ORG", "PERSON", "GPE"}:
                        results[f"NER:{ent.label_}"].append(ent.text)
            except OSError:
                pass
        except ImportError:
            pass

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
