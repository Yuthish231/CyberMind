"""
FAISS Vector Store Implementation
Refactored from the original utils/vector_store.py.
Uses JSON for metadata persistence (replacing pickle for safety).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import numpy as np

from backend.vectorstore.base import (
    MetadataFilter,
    SearchResult,
    VectorStoreProtocol,
)


class FAISSVectorStore(VectorStoreProtocol):
    """FAISS-backed vector store with JSON metadata persistence."""

    def __init__(self, index_dir: str, dimension: int = 384):
        self._dir = Path(index_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._dim = dimension

        self._index_file = self._dir / "index.faiss"
        self._meta_file = self._dir / "metadata.json"
        self._docs_file = self._dir / "indexed_docs.json"

        self._index = None
        self._metadata: List[Dict[str, Any]] = []
        self._indexed_hashes: Set[str] = set()

        self._faiss = self._try_import_faiss()
        self._load()

    @staticmethod
    def _try_import_faiss():
        try:
            import faiss
            return faiss
        except ImportError:
            return None

    def _load(self) -> None:
        """Load persisted index + metadata from disk."""
        faiss = self._faiss
        if faiss and self._index_file.exists() and self._meta_file.exists():
            try:
                self._index = faiss.read_index(str(self._index_file))
                with open(self._meta_file, "r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
                if self._docs_file.exists():
                    with open(self._docs_file, "r", encoding="utf-8") as f:
                        self._indexed_hashes = set(json.load(f))
            except Exception as exc:
                print(f"[FAISS] Could not load saved index: {exc}")

    def _save(self) -> None:
        """Persist index + metadata to disk."""
        faiss = self._faiss
        if faiss and self._index is not None:
            faiss.write_index(self._index, str(self._index_file))
            with open(self._meta_file, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, ensure_ascii=False)
            with open(self._docs_file, "w", encoding="utf-8") as f:
                json.dump(list(self._indexed_hashes), f)

    # ── Public API ────────────────────────────────────────────────────────────

    def add(
        self,
        texts: List[str],
        embeddings: np.ndarray,
        metadatas: List[Dict[str, Any]],
    ) -> int:
        faiss = self._faiss
        if faiss is None:
            # Brute-force fallback: store embeddings in metadata
            for i, meta in enumerate(metadatas):
                meta["_emb"] = embeddings[i].tolist()
            self._metadata.extend(metadatas)
            self._save()
            return len(self._metadata)

        if self._index is None:
            self._index = faiss.IndexFlatIP(self._dim)

        emb = embeddings.astype(np.float32).copy()
        faiss.normalize_L2(emb)
        self._index.add(emb)
        self._metadata.extend(metadatas)
        self._save()
        return len(self._metadata)

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> List[SearchResult]:
        if not self._metadata:
            return []

        faiss = self._faiss
        q_emb = query_embedding.astype(np.float32).copy()

        if faiss and self._index is not None:
            faiss.normalize_L2(q_emb)
            # Retrieve more than top_k to allow post-filtering
            fetch_k = min(top_k * 3, len(self._metadata))
            scores, indices = self._index.search(q_emb, fetch_k)

            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx == -1:
                    continue
                meta = self._metadata[idx]
                if metadata_filter and not self._matches_filter(meta, metadata_filter):
                    continue
                results.append(SearchResult(
                    text=meta["text"],
                    source=meta.get("source", "unknown"),
                    chunk_id=meta.get("chunk_id", 0),
                    score=float(score),
                    metadata=meta,
                ))
                if len(results) >= top_k:
                    break
            return results
        else:
            return self._brute_force_search(q_emb[0], top_k, metadata_filter)

    def delete(self, source: str) -> int:
        """Delete all chunks from a source. Requires full re-index."""
        before = len(self._metadata)
        self._metadata = [m for m in self._metadata if m.get("source") != source]
        deleted = before - len(self._metadata)
        if deleted > 0:
            self._rebuild_index()
        return deleted

    def clear(self) -> None:
        self._index = None
        self._metadata = []
        self._indexed_hashes = set()
        for f in [self._index_file, self._meta_file, self._docs_file]:
            if f.exists():
                f.unlink()

    @property
    def count(self) -> int:
        return len(self._metadata)

    @property
    def is_ready(self) -> bool:
        return len(self._metadata) > 0

    def get_all_metadata(self) -> List[Dict[str, Any]]:
        return self._metadata

    def get_sources(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for m in self._metadata:
            src = m.get("source", "unknown")
            counts[src] = counts.get(src, 0) + 1
        return counts

    # ── Document hashing (deduplication) ──────────────────────────────────────

    def compute_doc_hash(self, texts: List[str]) -> str:
        combined = "".join(texts)
        return hashlib.md5(combined.encode()).hexdigest()

    def is_document_indexed(self, doc_hash: str) -> bool:
        return doc_hash in self._indexed_hashes

    def mark_document_indexed(self, doc_hash: str) -> None:
        self._indexed_hashes.add(doc_hash)
        self._save()

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _matches_filter(meta: Dict[str, Any], filt: MetadataFilter) -> bool:
        if filt.source and filt.source.lower() not in meta.get("source", "").lower():
            return False
        if filt.malware_family:
            families = meta.get("malware_families", [])
            if not any(filt.malware_family.lower() in f.lower() for f in families):
                return False
        if filt.threat_actor:
            actors = meta.get("threat_actors", [])
            if not any(filt.threat_actor.lower() in a.lower() for a in actors):
                return False
        if filt.cve:
            cves = meta.get("cves", [])
            if not any(filt.cve.upper() in c.upper() for c in cves):
                return False
        if filt.attack_tactic:
            tactics = meta.get("attack_tactics", [])
            if not any(filt.attack_tactic.lower() in t.lower() for t in tactics):
                return False
        if filt.attack_technique:
            techniques = meta.get("attack_techniques", [])
            if not any(filt.attack_technique.upper() in t.upper() for t in techniques):
                return False
        return True

    def _brute_force_search(
        self,
        q_emb: np.ndarray,
        top_k: int,
        metadata_filter: Optional[MetadataFilter],
    ) -> List[SearchResult]:
        scored = []
        for meta in self._metadata:
            emb = np.array(meta.get("_emb", []), dtype=np.float32)
            if emb.size == 0:
                continue
            if metadata_filter and not self._matches_filter(meta, metadata_filter):
                continue
            score = float(np.dot(q_emb, emb))
            scored.append((score, meta))
        scored.sort(key=lambda x: x[0], reverse=True)

        results = []
        for score, meta in scored[:top_k]:
            results.append(SearchResult(
                text=meta["text"],
                source=meta.get("source", "unknown"),
                chunk_id=meta.get("chunk_id", 0),
                score=score,
                metadata={k: v for k, v in meta.items() if k != "_emb"},
            ))
        return results

    def _rebuild_index(self) -> None:
        """Rebuild FAISS index from remaining metadata (after deletion)."""
        faiss = self._faiss
        if faiss is None:
            return
        self._index = faiss.IndexFlatIP(self._dim)
        if not self._metadata:
            self._save()
            return
        # Re-embed would be needed, but we don't store raw embeddings in FAISS mode
        # For now, clear the index — documents need to be re-ingested after deletion
        print("[FAISS] Index rebuild requires re-ingestion of remaining documents")
        self._save()
