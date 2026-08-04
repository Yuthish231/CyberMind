"""
Summarizer — Refactored to use LLM abstraction layer.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.llm.base import LLMProtocol, Message


class Summarizer:
    """Summarize document chunks into executive threat briefs using the LLM abstraction."""

    def __init__(self, llm: LLMProtocol, prompts_dir: Optional[Path] = None):
        self.llm = llm
        self._prompts_dir = prompts_dir

    def summarize(self, chunks: List[Dict[str, Any]], max_chunks: int = 20) -> str:
        if not chunks:
            return "No chunks available to summarize. Please upload documents first."

        selected = chunks[:max_chunks]
        combined = "\n\n".join(
            f"[{c.get('source', 'doc')} | chunk {c.get('chunk_id', i)}]\n{c['text']}"
            for i, c in enumerate(selected)
        )

        prompt_text = self._load_prompt("executive_brief")
        if not prompt_text:
            prompt_text = self._default_prompt()

        messages = [
            Message(role="system", content=prompt_text),
            Message(role="user", content=f"Summarize the following threat report excerpts:\n\n{combined[:12000]}"),
        ]

        if self.llm.is_available():
            response = self.llm.generate(messages, temperature=0.3)
            if response.text.strip():
                return response.text

        return self._extractive_summary(selected)

    def summarize_with_template(
        self,
        chunks: List[Dict[str, Any]],
        template_name: str,
        max_chunks: int = 20,
    ) -> str:
        """Summarize using a specific prompt template."""
        prompt_text = self._load_prompt(template_name)
        if not prompt_text:
            return self.summarize(chunks, max_chunks)

        selected = chunks[:max_chunks]
        combined = "\n\n".join(c["text"] for c in selected)

        messages = [
            Message(role="system", content=prompt_text),
            Message(role="user", content=combined[:12000]),
        ]

        if self.llm.is_available():
            response = self.llm.generate(messages, temperature=0.3)
            if response.text.strip():
                return response.text

        return self._extractive_summary(selected)

    def _load_prompt(self, name: str) -> Optional[str]:
        if not self._prompts_dir:
            return None
        path = self._prompts_dir / f"{name}.txt"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    @staticmethod
    def _default_prompt() -> str:
        return """You are a cybersecurity threat intelligence analyst.
Summarize the following threat report excerpts into a structured executive brief.

Structure your summary as:
## Executive Summary
(2-3 sentence overview)

## Key Threat Actors
(bullet list if found)

## Attack Techniques & TTPs
(bullet list with MITRE ATT&CK references if available)

## Indicators of Compromise
(IPs, domains, hashes, CVEs found)

## Recommended Actions
(3-5 actionable mitigations)

Be concise, technical, and actionable."""

    @staticmethod
    def _extractive_summary(chunks: List[Dict[str, Any]]) -> str:
        if not chunks:
            return "No chunks available."

        all_text = " ".join(c["text"] for c in chunks)
        sentences = re.split(r"(?<=[.!?])\s+", all_text)

        important_terms = [
            "attack", "malware", "ransomware", "phishing", "threat", "actor",
            "vulnerability", "exploit", "CVE", "IOC", "indicator", "campaign",
            "backdoor", "botnet", "C2", "command", "control", "lateral",
            "privilege", "escalation", "exfiltration", "persistence",
        ]

        scored = []
        for sent in sentences:
            if len(sent.split()) < 5:
                continue
            score = sum(1 for t in important_terms if t.lower() in sent.lower())
            scored.append((score, sent.strip()))

        scored.sort(reverse=True)
        top = [s for _, s in scored[:8]]
        sources = sorted({c.get("source", "unknown") for c in chunks})

        lines = [
            f"## Executive Summary (Extracted from {len(chunks)} chunks)\n",
            f"*Source Documents: {', '.join(sources)}*\n",
            "---",
            "### Key Extracted Sentences\n",
        ]
        lines.extend(f"- {s}" for s in top)
        lines.append("\n---")
        lines.append("*Tip: Configure an LLM for AI-powered summaries.*")
        return "\n".join(lines)
