"""
Summary Service — Orchestrates document summarization.
"""

from __future__ import annotations

from typing import Any

from backend.summarization.summarizer import Summarizer

TEMPLATES = [
    "threat_summary",
    "ioc_analysis",
    "malware_analysis",
    "attack_mapping",
    "executive_brief",
    "incident_report",
    "detection_rule",
]


class SummaryService:
    """High-level summarization orchestration."""

    def __init__(self, summarizer: Summarizer):
        self.summarizer = summarizer

    def summarize(
        self,
        chunks: list[dict[str, Any]],
        template: str = "executive_brief",
        max_chunks: int = 20,
    ) -> tuple[str, int]:
        """Returns (summary, number of chunks it covers)."""
        if template not in TEMPLATES:
            raise ValueError(f"Unknown template: {template}")
        return self.summarizer.summarize(chunks, template, max_chunks)

    @property
    def available_templates(self) -> list[str]:
        return list(TEMPLATES)
