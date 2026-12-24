"""
Summarizer — turns document chunks into threat briefs using the LLM abstraction.
"""

from __future__ import annotations

import re
from itertools import chain, zip_longest
from pathlib import Path
from typing import Any

from backend.llm.base import LLMProtocol, Message

IMPORTANT_TERMS = [
    "attack", "malware", "ransomware", "phishing", "threat", "actor",
    "vulnerability", "exploit", "CVE", "IOC", "indicator", "campaign",
    "backdoor", "botnet", "C2", "command", "control", "lateral",
    "privilege", "escalation", "exfiltration", "persistence",
]  # fmt: skip
_TERM_RES = [re.compile(rf"\b{re.escape(t)}", re.IGNORECASE) for t in IMPORTANT_TERMS]


class Summarizer:
    """Summarize document chunks using one of the prompt templates."""

    def __init__(self, llm: LLMProtocol, prompts_dir: Path | str):
        self.llm = llm
        path = Path(prompts_dir)
        if not path.is_absolute():
            from backend.config.settings import PROJECT_ROOT

            path = (PROJECT_ROOT / path).resolve()
        self._prompts_dir = path

    def summarize(
        self,
        chunks: list[dict[str, Any]],
        template: str = "executive_brief",
        max_chunks: int = 20,
    ) -> tuple[str, int]:
        """Returns (summary, number of chunks it covers)."""
        if not chunks:
            return "No chunks available to summarize. Please upload documents first.", 0

        selected = self._select(chunks, max_chunks)
        prompt = (self._prompts_dir / f"{template}.txt").read_text(encoding="utf-8")
        excerpts = "\n\n".join(
            f"[{c.get('source', 'doc')} | chunk {c.get('chunk_id', i)}]\n{c['text']}"
            for i, c in enumerate(selected)
        )
        response = self.llm.generate(
            [
                Message(role="system", content=prompt),
                Message(role="user", content=f"Threat report excerpts:\n\n{excerpts}"),
            ],
            temperature=0.3,
        )
        text = response.text.strip() or self._extractive_summary(selected)
        return text, len(selected)

    def _select(self, chunks: list[dict[str, Any]], max_chunks: int) -> list[dict[str, Any]]:
        """Take chunks from every document in turn, within the chunk and size limits.

        Taking the first N would summarise only the first uploaded report.
        """
        by_source: dict[str, list[dict[str, Any]]] = {}
        for chunk in chunks:
            by_source.setdefault(chunk.get("source", "unknown"), []).append(chunk)

        selected: list[dict[str, Any]] = []
        size = 0
        for chunk in filter(None, chain.from_iterable(zip_longest(*by_source.values()))):
            size += len(chunk["text"])
            if selected and (len(selected) >= max_chunks or size > self.llm.max_input_chars):
                break
            selected.append(chunk)

        order = {source: i for i, source in enumerate(by_source)}
        return sorted(
            selected, key=lambda c: (order[c.get("source", "unknown")], c.get("chunk_id", 0))
        )

    def _extractive_summary(self, chunks: list[dict[str, Any]]) -> str:
        scored: dict[str, int] = {}  # keyed by sentence: chunks overlap
        for chunk in chunks:
            for sentence in re.split(r"(?<=[.!?])\s+", chunk["text"]):
                sentence = " ".join(sentence.split())
                if len(sentence.split()) >= 5:
                    scored[sentence] = sum(1 for t in _TERM_RES if t.search(sentence))
        top = sorted(scored, key=lambda s: -scored[s])[:8]
        sources = sorted({c.get("source", "unknown") for c in chunks})
        reason = self.llm.last_error or "it returned an empty answer"

        return "\n".join(
            [
                f"## Key Sentences (extracted from {len(chunks)} chunks)\n",
                f"*Source documents: {', '.join(sources)}*\n",
                *(f"- {s}" for s in top),
                "\n---",
                f"⚠️ *No AI summary from {self.llm.provider_name} "
                f"({self.llm.model_name}): {reason}*",
            ]
        )
