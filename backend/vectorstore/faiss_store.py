"""
FAISS Vector Store Implementation
Uses JSON for metadata persistence (replacing pickle for safety).
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from backend.vectorstore.base import (
    MetadataFilter,
    SearchResult,
    VectorStoreProtocol,
)

logger = logging.getLogger(__name__)


class FAISSVectorStore(VectorStoreProtocol):
    """FAISS-backed vector store with JSON metadata persistence.

    The UI and the API can share one index directory from separate processes, so
    every public operation first picks up changes another process has saved.
    """

    def __init__(self, index_dir: str, dimension: int = 384, embedding_model: str = ""):
        import faiss

        path = Path(index_dir)
        if not path.is_absolute():
            from backend.config.settings import PROJECT_ROOT

            path = (PROJECT_ROOT / path).resolve()
        self._dir = path
        self._dir.mkdir(parents=True, exist_ok=True)
        self._dim = dimension
        self._embedding_model = embedding_model

        self._index_file = self._dir / "index.faiss"
        self._meta_file = self._dir / "metadata.json"
        self._docs_file = self._dir / "indexed_docs.json"
        self._info_file = self._dir / "index_info.json"

        self._faiss = faiss
        self._lock = threading.RLock()
        self._index = faiss.IndexFlatIP(dimension)
        self._metadata: list[dict[str, Any]] = []
        # Hashes of documents stored before chunks carried their own doc_hash.
        self._legacy_hashes: set[str] = set()
        self._version = 0
        self._stamp: tuple | None = None
        self.needs_reindex = False
        self._sync()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _disk_stamp(self) -> tuple | None:
        try:
            stat = self._meta_file.stat()
            return stat.st_mtime_ns, stat.st_size
        except FileNotFoundError:
            return None

    def _sync(self) -> None:
        """Load from disk if the saved files are not the ones already in memory."""
        stamp = self._disk_stamp()
        if stamp == self._stamp:
            return
        self._stamp = stamp
        self._version += 1
        self._index = self._faiss.IndexFlatIP(self._dim)
        self._metadata = []
        self._legacy_hashes = set()
        self.needs_reindex = False
        if stamp is None:
            return

        try:
            self._metadata = json.loads(self._meta_file.read_text(encoding="utf-8"))
            if self._docs_file.exists():
                self._legacy_hashes = set(json.loads(self._docs_file.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            logger.error("Could not read saved chunks in %s: %s", self._dir, exc)
            self._metadata = []
            return

        # The chunk text is the source of truth; vectors that do not line up with it
        # (other embedding model, damaged file) are flagged to be recomputed.
        try:
            raw = np.frombuffer(self._index_file.read_bytes(), dtype=np.uint8)
            index = self._faiss.deserialize_index(raw)
            model = self._embedding_model
            if self._info_file.exists():
                info = json.loads(self._info_file.read_text(encoding="utf-8"))
                model = info.get("embedding_model", model)
            usable = (
                index.ntotal == len(self._metadata)
                and index.d == self._dim
                and model == self._embedding_model
            )
        except Exception as exc:
            logger.warning("Could not read %s: %s", self._index_file, exc)
            usable = False
        if usable:
            self._index = index
        elif self._metadata:
            logger.warning("Saved vectors do not match the stored chunks; re-embedding needed")
            self.needs_reindex = True

    def _save(self) -> None:
        """Persist everything, replacing each file atomically (metadata last)."""
        info = {"embedding_model": self._embedding_model, "dimension": self._dim}
        self._write(self._index_file, self._faiss.serialize_index(self._index).tobytes())
        self._write(self._info_file, json.dumps(info).encode())
        self._write(self._docs_file, json.dumps(sorted(self._legacy_hashes)).encode())
        self._write(self._meta_file, json.dumps(self._metadata, ensure_ascii=False).encode("utf-8"))
        self._stamp = self._disk_stamp()
        self._version += 1

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_bytes(data)
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: another process is reading the file
                if attempt == 9:
                    raise
                time.sleep(0.05)

    def _normalized(self, embeddings: np.ndarray) -> np.ndarray:
        emb = np.array(embeddings, dtype=np.float32, order="C")  # copy: normalised in place
        if emb.ndim != 2 or emb.shape[1] != self._dim:
            raise ValueError(f"Expected embeddings of shape (N, {self._dim}), got {emb.shape}")
        self._faiss.normalize_L2(emb)
        return emb

    # ── Public API ────────────────────────────────────────────────────────────

    def add(
        self,
        texts: list[str],
        embeddings: np.ndarray,
        metadatas: list[dict[str, Any]],
    ) -> int:
        if not len(texts) == len(embeddings) == len(metadatas):
            raise ValueError("texts, embeddings and metadatas must have the same length")
        emb = self._normalized(embeddings)
        with self._lock:
            self._sync()
            if self.needs_reindex:
                raise RuntimeError("Saved vectors are stale; call reindex() before adding")
            self._index.add(emb)
            self._metadata.extend(metadatas)
            self._save()
            return len(self._metadata)

    def reindex(self, embeddings: np.ndarray) -> None:
        """Replace all vectors with fresh ones for the stored chunks, in order."""
        emb = self._normalized(embeddings)
        with self._lock:
            if len(emb) != len(self._metadata):
                raise ValueError("reindex() needs one embedding per stored chunk")
            self._index = self._faiss.IndexFlatIP(self._dim)
            self._index.add(emb)
            self.needs_reindex = False
            self._save()

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[SearchResult]:
        with self._lock:
            self._sync()
            if self._index.ntotal == 0:
                return []
            # Filtering happens after the vector search, so rank everything then.
            fetch_k = self._index.ntotal if metadata_filter else min(top_k, self._index.ntotal)
            scores, indices = self._index.search(self._normalized(query_embedding), fetch_k)

            results: list[SearchResult] = []
            for score, idx in zip(scores[0], indices[0], strict=True):
                if idx == -1:
                    continue
                meta = self._metadata[idx]
                if metadata_filter and not metadata_filter.matches(meta):
                    continue
                results.append(
                    SearchResult(
                        text=meta["text"],
                        source=meta.get("source", "unknown"),
                        chunk_id=meta.get("chunk_id", 0),
                        score=float(score),
                        metadata=meta,
                    )
                )
                if len(results) >= top_k:
                    break
            return results

    def delete(self, source: str) -> int:
        """Delete all chunks from a source, keeping every other document searchable."""
        with self._lock:
            self._sync()
            keep = [i for i, m in enumerate(self._metadata) if m.get("source") != source]
            deleted = len(self._metadata) - len(keep)
            if deleted == 0:
                return 0
            if not self.needs_reindex:
                vectors = self._index.reconstruct_n(0, self._index.ntotal)[keep]
                self._index = self._faiss.IndexFlatIP(self._dim)
                if keep:
                    self._index.add(vectors)
            self._metadata = [self._metadata[i] for i in keep]
            # Old hashes do not say which document they belong to; drop them so the
            # deleted one can be uploaded again.
            self._legacy_hashes = set()
            self._save()
            return deleted

    def clear(self) -> None:
        with self._lock:
            for f in (self._meta_file, self._index_file, self._docs_file, self._info_file):
                f.unlink(missing_ok=True)
            self._index = self._faiss.IndexFlatIP(self._dim)
            self._metadata = []
            self._legacy_hashes = set()
            self.needs_reindex = False
            self._stamp = None
            self._version += 1

    @property
    def count(self) -> int:
        return len(self.get_all_metadata())

    @property
    def is_ready(self) -> bool:
        return self.count > 0

    @property
    def version(self) -> int:
        with self._lock:
            self._sync()
            return self._version

    def get_all_metadata(self) -> list[dict[str, Any]]:
        with self._lock:
            self._sync()
            return list(self._metadata)

    def get_sources(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for m in self.get_all_metadata():
            src = m.get("source", "unknown")
            counts[src] = counts.get(src, 0) + 1
        return counts

    def is_document_indexed(self, doc_hash: str) -> bool:
        metadata = self.get_all_metadata()
        return doc_hash in self._legacy_hashes or any(
            m.get("doc_hash") == doc_hash for m in metadata
        )
