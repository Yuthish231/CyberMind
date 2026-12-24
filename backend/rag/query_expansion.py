"""
Query Expansion and Multi-Query Generation
Expands abbreviations and generates multiple search queries.
"""

from __future__ import annotations

import logging
import re

from backend.llm.base import LLMProtocol, Message

logger = logging.getLogger(__name__)


# ── Cybersecurity abbreviation expansions ─────────────────────────────────────
CYBER_EXPANSIONS = {
    "CVE": "Common Vulnerabilities and Exposures",
    "CVSS": "Common Vulnerability Scoring System",
    "CWE": "Common Weakness Enumeration",
    "CAPEC": "Common Attack Pattern Enumeration and Classification",
    "IOC": "Indicator of Compromise",
    "IOA": "Indicator of Attack",
    "TTP": "Tactics Techniques and Procedures",
    "APT": "Advanced Persistent Threat",
    "C2": "Command and Control",
    "C&C": "Command and Control",
    "RAT": "Remote Access Trojan",
    "RCE": "Remote Code Execution",
    "XSS": "Cross-Site Scripting",
    "CSRF": "Cross-Site Request Forgery",
    "SQLi": "SQL Injection",
    "LFI": "Local File Inclusion",
    "RFI": "Remote File Inclusion",
    "SSRF": "Server-Side Request Forgery",
    "WAF": "Web Application Firewall",
    "IDS": "Intrusion Detection System",
    "IPS": "Intrusion Prevention System",
    "SIEM": "Security Information and Event Management",
    "SOC": "Security Operations Center",
    "EDR": "Endpoint Detection and Response",
    "XDR": "Extended Detection and Response",
    "MDR": "Managed Detection and Response",
    "SOAR": "Security Orchestration Automation and Response",
    "DLP": "Data Loss Prevention",
    "MFA": "Multi-Factor Authentication",
    "RBAC": "Role-Based Access Control",
    "OSINT": "Open Source Intelligence",
    "CTI": "Cyber Threat Intelligence",
    "YARA": "malware pattern matching rule",
    "STIX": "Structured Threat Information Expression",
    "TAXII": "Trusted Automated eXchange of Intelligence Information",
}

# Also ordinary words (or, for IPS, the plural of "IP"): only expand the exact form.
_CASE_SENSITIVE = {"RAT", "IPS", "IDS", "SOC", "SOAR"}


def expand_query(query: str) -> str:
    """
    Expand cybersecurity abbreviations in a query.
    Example: "CVE" → "CVE (Common Vulnerabilities and Exposures)"
    """
    expanded = query
    for abbr, full in CYBER_EXPANSIONS.items():
        flags = 0 if abbr in _CASE_SENSITIVE else re.IGNORECASE
        # The optional "s" covers plurals ("IOCs", "CVEs"); the dash guard leaves
        # identifiers such as CVE-2021-40444 intact.
        pattern = re.compile(rf"\b{re.escape(abbr)}s?\b(?!-\w)", flags)
        # Only expand if not already expanded
        if full.lower() not in expanded.lower():
            expanded = pattern.sub(lambda m, full=full: f"{m.group()} ({full})", expanded, count=1)
    return expanded


def generate_multi_queries(
    query: str,
    llm: LLMProtocol | None = None,
    num_queries: int = 3,
) -> list[str]:
    """
    Generate multiple semantically related search queries from the original.
    Uses LLM if available, otherwise uses simple keyword expansion.
    """
    queries = [query]

    if llm and llm.is_available():
        try:
            messages = [
                Message(
                    role="system",
                    content="You are a cybersecurity search query generator. "
                    "Generate alternative search queries to find relevant threat intelligence.",
                ),
                Message(
                    role="user",
                    content=f"Generate {num_queries} alternative search queries for: '{query}'\n"
                    f"Return only the queries, one per line. No numbering or explanation.",
                ),
            ]
            response = llm.generate(messages, temperature=0.7, max_tokens=200)
            if response.text:
                lines = [ln.strip() for ln in response.text.splitlines() if ln.strip()]
                queries.extend(lines[:num_queries])
        except Exception as e:
            logger.warning("Multi-query generation failed: %s", e)

    # Always add expanded version
    expanded = expand_query(query)
    if expanded != query:
        queries.append(expanded)

    return queries
