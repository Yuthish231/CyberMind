"""
NER-based IOC Extractor
Identifies Indicators of Compromise from text using regex patterns + optional spaCy.
IOC types: IP addresses, domains, URLs, MD5/SHA hashes, CVE IDs,
           malware names, threat actor names, MITRE ATT&CK techniques.
"""

import re
from typing import List, Dict, Any
from collections import defaultdict

# ── Optional spaCy ────────────────────────────────────────────────────────────
try:
    import spacy
    try:
        NLP = spacy.load("en_core_web_sm")
        SPACY_OK = True
    except OSError:
        SPACY_OK = False
except ImportError:
    SPACY_OK = False


# ── IOC Regex Patterns ────────────────────────────────────────────────────────
PATTERNS: Dict[str, re.Pattern] = {
    "IP Address": re.compile(
        r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}"
        r"(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
    ),
    "Domain": re.compile(
        r"\b(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)"
        r"+(?:com|net|org|gov|edu|io|co|info|biz|ru|cn|de|uk|onion)\b",
        re.IGNORECASE,
    ),
    "URL": re.compile(
        r"https?://[^\s\"'<>]{4,}",
        re.IGNORECASE,
    ),
    "Email": re.compile(
        r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
    ),
    "MD5 Hash": re.compile(r"\b[0-9a-fA-F]{32}\b"),
    "SHA1 Hash": re.compile(r"\b[0-9a-fA-F]{40}\b"),
    "SHA256 Hash": re.compile(r"\b[0-9a-fA-F]{64}\b"),
    "CVE ID": re.compile(
        r"\bCVE-\d{4}-\d{4,7}\b",
        re.IGNORECASE,
    ),
    "MITRE ATT&CK": re.compile(
        r"\bT\d{4}(?:\.\d{3})?\b"
    ),
    "Registry Key": re.compile(
        r"HKEY_[A-Z_]+(?:\\[^\s\"'<>]+)+",
        re.IGNORECASE,
    ),
    "File Path (Windows)": re.compile(
        r"[A-Za-z]:\\(?:[^\\\/:*?\"<>|\r\n]+\\)*[^\\\/:*?\"<>|\r\n]*"
    ),
    "File Path (Unix)": re.compile(
        r"(?:^|[\s\"'])(/(?:[^\s/\"']+/)*[^\s/\"']+)",
        re.MULTILINE,
    ),
}

# ── Known threat actor / malware keyword lists ────────────────────────────────
THREAT_ACTORS: List[str] = [
    "APT1","APT28","APT29","APT32","APT33","APT34","APT38","APT40","APT41",
    "Cozy Bear","Fancy Bear","Sandworm","Lazarus Group","Kimsuky","Equation Group",
    "DarkSide","REvil","LockBit","BlackMatter","Conti","Cl0p","ALPHV","BlackCat",
    "Scattered Spider","UNC2452","UNC4034","TA505","FIN7","FIN11",
]

MALWARE_NAMES: List[str] = [
    "Emotet","TrickBot","Qakbot","Cobalt Strike","Mimikatz","BloodHound",
    "PowerSploit","Metasploit","Ryuk","WannaCry","NotPetya","Petya","SUNBURST",
    "TEARDROP","BEACON","PlugX","AsyncRAT","RedLine","Raccoon","Vidar",
    "AgentTesla","FormBook","NanoCore","njRAT","Remcos","DarkComet",
    "ZLoader","IcedID","BazarLoader","Brute Ratel","Sliver","Havoc",
]

_ACTOR_RE   = re.compile(r"\b(?:" + "|".join(re.escape(a) for a in THREAT_ACTORS)  + r")\b", re.IGNORECASE)
_MALWARE_RE = re.compile(r"\b(?:" + "|".join(re.escape(m) for m in MALWARE_NAMES)  + r")\b", re.IGNORECASE)


class NERExtractor:
    """Extract IOCs from arbitrary text."""

    def extract(self, text: str) -> Dict[str, List[str]]:
        """
        Returns a dict mapping IOC type → sorted unique list of values.
        """
        print(f"\n[NER.extract] ╔════ STARTING EXTRACTION ════")
        print(f"[NER.extract] Text length: {len(text)} chars")
        print(f"[NER.extract] First 100 chars: {text[:100]}")
        print(f"[NER.extract] SPACY_OK={SPACY_OK}, Patterns available: {len(PATTERNS)}")
        
        results: Dict[str, List[str]] = defaultdict(list)

        # ── Regex-based extraction ─────────────────────────────────────────────
        for label, pattern in PATTERNS.items():
            try:
                matches = pattern.findall(text)
                if matches:
                    print(f"[NER.extract]   ✓ {label}: Found {len(matches)} matches → {matches[:2]}...")
                    # findall may return tuples (capturing groups) → take group 0
                    flat = []
                    for m in matches:
                        flat.append(m[0] if isinstance(m, tuple) else m)
                    results[label].extend(flat)
                else:
                    print(f"[NER.extract]   ✗ {label}: No matches")
            except Exception as e:
                print(f"[NER.extract ERROR] {label} pattern failed: {e}")

        # ── Keyword-based threat actors & malware ─────────────────────────────
        try:
            actors  = _ACTOR_RE.findall(text)
            malware = _MALWARE_RE.findall(text)
            if actors or malware:
                print(f"[NER.extract]   ✓ Threat Actors: {len(actors)} found")
                print(f"[NER.extract]   ✓ Malware: {len(malware)} found")
            else:
                print(f"[NER.extract]   ✗ Threat Actors: 0 found")
                print(f"[NER.extract]   ✗ Malware: 0 found")
            if actors:
                results["Threat Actor"].extend(actors)
            if malware:
                results["Malware"].extend(malware)
        except Exception as e:
            print(f"[NER.extract ERROR] Threat actor/malware extraction failed: {e}")

        # ── spaCy NER for ORG / PERSON that might be actors ──────────────────
        if SPACY_OK:
            try:
                print(f"[NER.extract] spaCy enabled, processing {len(text)} chars...")
                doc = NLP(text[:50_000])   # cap at 50 k chars
                ner_entities = {}
                for ent in doc.ents:
                    if ent.label_ in {"ORG", "PERSON", "GPE"}:
                        if ent.label_ not in ner_entities:
                            ner_entities[ent.label_] = 0
                        ner_entities[ent.label_] += 1
                        results[f"NER:{ent.label_}"].append(ent.text)
                if ner_entities:
                    print(f"[NER.extract]   ✓ spaCy results: {ner_entities}")
                else:
                    print(f"[NER.extract]   ✗ spaCy results: No entities found")
            except Exception as e:
                print(f"[NER.extract ERROR] spaCy processing failed: {e}")
        else:
            print(f"[NER.extract] spaCy not available (SPACY_OK={SPACY_OK})")

        # Deduplicate & sort
        final_results = {k: sorted(set(v)) for k, v in results.items() if v}
        total_iocs = sum(len(v) for v in final_results.values())
        print(f"[NER.extract] ╚════ EXTRACTION COMPLETE: {len(final_results)} categories, {total_iocs} IOCs ════\n")
        return final_results

    def extract_from_chunks(self, chunks: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Aggregate IOC extraction across multiple document chunks."""
        print(f"\n[NER.extract_from_chunks] ╔════ PROCESSING {len(chunks)} CHUNKS ════")
        combined: Dict[str, List[str]] = defaultdict(list)
        
        if not chunks:
            print(f"[NER.extract_from_chunks] No chunks provided!")
            print(f"[NER.extract_from_chunks] ╚════ COMPLETE ════\n")
            return {}
        
        total_text_length = sum(len(chunk.get("text", "")) for chunk in chunks)
        print(f"[NER.extract_from_chunks] Total text to process: {total_text_length} chars")
        
        for i, chunk in enumerate(chunks):
            try:
                text = chunk.get("text", "")
                source = chunk.get("source", "unknown")
                if not text:
                    print(f"[NER.extract_from_chunks] Chunk {i+1}/{len(chunks)} (from {source}): EMPTY TEXT - SKIPPING")
                    continue
                    
                print(f"[NER.extract_from_chunks] Chunk {i+1}/{len(chunks)} (from {source}): {len(text)} chars")
                result = self.extract(text)
                
                if result:
                    for ioc_type, values in result.items():
                        print(f"[NER.extract_from_chunks]   → {ioc_type}: {len(values)} items")
                        combined[ioc_type].extend(values)
                else:
                    print(f"[NER.extract_from_chunks]   → No IOCs found in this chunk")
            except Exception as e:
                print(f"[NER.extract_from_chunks ERROR] Chunk {i+1} failed: {e}")
        
        final = {k: sorted(set(v)) for k, v in combined.items()}
        total_iocs = sum(len(v) for v in final.values())
        print(f"[NER.extract_from_chunks] ╚════ COMPLETE: {len(final)} categories, {total_iocs} total IOCs ════\n")
        return final

    @staticmethod
    def get_ioc_count(iocs: Dict[str, List[str]]) -> int:
        return sum(len(v) for v in iocs.values())

    @staticmethod
    def to_flat_list(iocs: Dict[str, List[str]]) -> List[Dict[str, str]]:
        """Convert IOC dict to flat records for table display."""
        rows = []
        for ioc_type, values in iocs.items():
            for val in values:
                rows.append({"type": ioc_type, "value": val})
        return rows
