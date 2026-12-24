"""
Semantic Chunker with Parent-Child Hierarchy
Replaces word-count chunking with sentence-boundary-aware chunking.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Chunk:
    """A text chunk with metadata."""

    text: str
    source: str
    chunk_id: int
    parent_chunk_id: int | None = None
    is_parent: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.metadata,
            "text": self.text,
            "source": self.source,
            "chunk_id": self.chunk_id,
            "parent_chunk_id": self.parent_chunk_id,
            "is_parent": self.is_parent,
        }


class SemanticChunker:
    """
    Chunks text at sentence boundaries with configurable sizes.
    Supports parent-child hierarchy for context expansion.
    """

    # Keeps the whitespace after each sentence, so joining pieces restores the text.
    SENTENCE = re.compile(r".+?(?:[.!?](?=\s)\s+|\n+|$)", re.DOTALL)

    def __init__(
        self,
        chunk_size: int = 1500,
        chunk_overlap: int = 200,
        parent_chunk_size: int = 4000,
        child_chunk_size: int = 500,
    ):
        if chunk_size <= 0 or not 0 <= chunk_overlap < chunk_size:
            raise ValueError("chunk_overlap must be at least 0 and smaller than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.parent_chunk_size = parent_chunk_size
        self.child_chunk_size = child_chunk_size

    def _sentences(self, text: str) -> list[str]:
        """Sentences / lines, with any longer than a chunk cut at word boundaries."""
        pieces = []
        for sentence in self.SENTENCE.findall(text):
            while len(sentence) > self.chunk_size:
                cut = sentence.rfind(" ", self.chunk_size // 2, self.chunk_size) + 1
                cut = cut or self.chunk_size
                pieces.append(sentence[:cut])
                sentence = sentence[cut:]
            if sentence:
                pieces.append(sentence)
        return pieces

    def chunk_text(
        self,
        text: str,
        source: str,
        metadata: dict[str, Any] | None = None,
    ) -> list[Chunk]:
        """
        Overlapping chunks of at most ``chunk_size`` characters at sentence boundaries.
        """
        chunks: list[Chunk] = []

        def emit(sentences: list[str]) -> None:
            chunk_text = "".join(sentences).strip()
            if chunk_text:
                chunks.append(Chunk(chunk_text, source, len(chunks), metadata=dict(metadata or {})))

        current: list[str] = []
        for sentence in self._sentences(text):
            if current and sum(map(len, current)) + len(sentence) > self.chunk_size:
                emit(current)
                # Carry whole trailing sentences over, as far as the overlap allows
                overlap: list[str] = []
                room = min(self.chunk_overlap, self.chunk_size - len(sentence))
                for previous in reversed(current):
                    room -= len(previous)
                    if room < 0:
                        break
                    overlap.insert(0, previous)
                current = overlap
            current.append(sentence)
        emit(current)
        return chunks

    def chunk_parent_child(
        self,
        text: str,
        source: str,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[list[Chunk], list[Chunk]]:
        """
        Create parent-child chunk hierarchy.
        Parents: large chunks for context.
        Children: small chunks for precise retrieval.

        Returns (parent_chunks, child_chunks).
        """

        def chunker(size: int, overlap: int) -> SemanticChunker:
            return SemanticChunker(chunk_size=size, chunk_overlap=min(overlap, size // 4))

        parents = chunker(self.parent_chunk_size, 200).chunk_text(text, source, metadata)
        children: list[Chunk] = []
        child_chunker = chunker(self.child_chunk_size, 50)
        for parent in parents:
            parent.is_parent = True
            for child in child_chunker.chunk_text(parent.text, source, metadata):
                child.chunk_id = len(children)
                child.parent_chunk_id = parent.chunk_id
                children.append(child)
        return parents, children

    @staticmethod
    def get_stats(chunks: list[Chunk]) -> dict[str, Any]:
        total_words = sum(len(c.text.split()) for c in chunks)
        return {
            "num_chunks": len(chunks),
            "total_words": total_words,
            "avg_chunk_words": total_words // max(len(chunks), 1),
        }
