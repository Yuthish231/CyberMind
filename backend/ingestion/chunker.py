"""
Semantic Chunker with Parent-Child Hierarchy
Replaces word-count chunking with sentence-boundary-aware chunking.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Chunk:
    """A text chunk with metadata."""

    text: str
    source: str
    chunk_id: int
    parent_chunk_id: Optional[int] = None
    is_parent: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "text": self.text,
            "source": self.source,
            "chunk_id": self.chunk_id,
            "parent_chunk_id": self.parent_chunk_id,
            "is_parent": self.is_parent,
        }
        d.update(self.metadata)
        return d


class SemanticChunker:
    """
    Chunks text at sentence boundaries with configurable sizes.
    Supports parent-child hierarchy for context expansion.
    """

    SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")

    def __init__(
        self,
        chunk_size: int = 1500,
        chunk_overlap: int = 200,
        parent_chunk_size: int = 4000,
        child_chunk_size: int = 500,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.parent_chunk_size = parent_chunk_size
        self.child_chunk_size = child_chunk_size

    def chunk_text(
        self,
        text: str,
        source: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Chunk]:
        """
        Standard overlapping chunks at sentence boundaries.
        Returns list of Chunk objects.
        """
        sentences = self.SENTENCE_SPLIT.split(text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks: List[Chunk] = []
        current_chars = 0
        current_sentences: List[str] = []
        chunk_id = 0

        for sent in sentences:
            current_sentences.append(sent)
            current_chars += len(sent) + 1

            if current_chars >= self.chunk_size:
                chunk_text = " ".join(current_sentences)
                chunks.append(Chunk(
                    text=chunk_text,
                    source=source,
                    chunk_id=chunk_id,
                    metadata=metadata or {},
                ))
                chunk_id += 1

                # Keep overlap sentences
                overlap_chars = 0
                overlap_start = len(current_sentences)
                for i in range(len(current_sentences) - 1, -1, -1):
                    overlap_chars += len(current_sentences[i]) + 1
                    if overlap_chars >= self.chunk_overlap:
                        overlap_start = i
                        break
                current_sentences = current_sentences[overlap_start:]
                current_chars = sum(len(s) + 1 for s in current_sentences)

        # Remaining text
        if current_sentences:
            chunk_text = " ".join(current_sentences)
            chunks.append(Chunk(
                text=chunk_text,
                source=source,
                chunk_id=chunk_id,
                metadata=metadata or {},
            ))

        return chunks

    def chunk_parent_child(
        self,
        text: str,
        source: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> tuple[List[Chunk], List[Chunk]]:
        """
        Create parent-child chunk hierarchy.
        Parents: large chunks for context.
        Children: small chunks for precise retrieval.

        Returns (parent_chunks, child_chunks).
        """
        # Create parent chunks (large)
        parent_chunker = SemanticChunker(
            chunk_size=self.parent_chunk_size,
            chunk_overlap=200,
        )
        parents = parent_chunker.chunk_text(text, source, metadata)
        for p in parents:
            p.is_parent = True

        # Create children from each parent
        children: List[Chunk] = []
        child_id = 0
        for parent in parents:
            child_chunker = SemanticChunker(
                chunk_size=self.child_chunk_size,
                chunk_overlap=50,
            )
            sub_chunks = child_chunker.chunk_text(parent.text, source, metadata)
            for sc in sub_chunks:
                sc.chunk_id = child_id
                sc.parent_chunk_id = parent.chunk_id
                children.append(sc)
                child_id += 1

        return parents, children

    @staticmethod
    def get_stats(chunks: List[Chunk]) -> Dict[str, Any]:
        total_words = sum(len(c.text.split()) for c in chunks)
        return {
            "num_chunks": len(chunks),
            "total_words": total_words,
            "avg_chunk_words": total_words // max(len(chunks), 1),
        }
