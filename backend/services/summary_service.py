"""
Summary Service — Orchestrates document summarization.
"""

from __future__ import annotations

from typing import Any, Dict, List

from backend.summarization.summarizer import Summarizer


class SummaryService:
    """High-level summarization orchestration."""

    def __init__(self, summarizer: Summarizer):
        self.summarizer = summarizer

    def summarize_chunks(self, chunks: List[Dict[str, Any]], max_chunks: int = 20) -> str:
        return self.summarizer.summarize(chunks, max_chunks)

    def summarize_with_template(
        self,
        chunks: List[Dict[str, Any]],
        template: str,
        max_chunks: int = 20,
    ) -> str:
        return self.summarizer.summarize_with_template(chunks, template, max_chunks)

    @property
    def available_templates(self) -> List[str]:
        return [
            "threat_summary",
            "ioc_analysis",
            "malware_analysis",
            "attack_mapping",
            "executive_brief",
            "incident_report",
            "detection_rule",
        ]
