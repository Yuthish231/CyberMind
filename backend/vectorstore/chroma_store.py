"""
ChromaDB Vector Store Implementation
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from backend.vectorstore.base import MetadataFilter, SearchResult, VectorStoreProtocol

# Chroma metadata values must be scalars, so these are stored as joined strings.
LIST_FIELDS = (
    "malware_families",
    "threat_actors",
    "cves",
    "attack_tactics",
    "attack_techniques",
)


class ChromaVectorStore(VectorStoreProtocol):
    """ChromaDB-backed vector store."""

    def __init__(self, collection_name: str = "cybermind", persist_dir: str = "./data/chroma"):
        path = Path(persist_dir)
        if not path.is_absolute():
            from backend.config.settings import PROJECT_ROOT

            path = (PROJECT_ROOT / path).resolve()
        self._collection_name = collection_name
        self._persist_dir = str(path)
        self._changes = 0
        self._init_client()

    def _init_client(self) -> None:
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
        except ImportError as exc:
            raise ImportError(
                "chromadb is required for ChromaVectorStore. Install with: pip install chromadb"
            ) from exc

        self._client = chromadb.PersistentClient(
            path=self._persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._create_collection()

    def _create_collection(self):
        return self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _encode(meta: dict[str, Any]) -> dict[str, Any]:
        clean: dict[str, Any] = {}
        for k, v in meta.items():
            if k == "text" or v is None:
                continue  # text is stored as the document; Chroma has no nulls
            if isinstance(v, (list, tuple, set)):
                clean[k] = ",".join(str(x) for x in v)
            elif isinstance(v, (str, int, float, bool)):
                clean[k] = v
            else:
                clean[k] = str(v)
        return clean

    @staticmethod
    def _decode(meta: dict[str, Any] | None, text: str) -> dict[str, Any]:
        out = dict(meta or {})
        for name in LIST_FIELDS:
            out[name] = [v for v in str(out.get(name) or "").split(",") if v]
        out["text"] = text
        return out

    def add(
        self,
        texts: list[str],
        embeddings: np.ndarray,
        metadatas: list[dict[str, Any]],
    ) -> int:
        self._collection.upsert(
            ids=[
                f"{m.get('source', 'doc')}_{m.get('chunk_id', i)}" for i, m in enumerate(metadatas)
            ],
            documents=texts,
            embeddings=np.asarray(embeddings, dtype=np.float32).tolist(),
            metadatas=[self._encode(m) for m in metadatas],
        )
        self._changes += 1
        return self._collection.count()

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: MetadataFilter | None = None,
    ) -> list[SearchResult]:
        total = self.count
        if total == 0:
            return []
        # Chroma cannot do the substring matching MetadataFilter needs, so rank
        # everything and filter here.
        found = self._collection.query(
            query_embeddings=np.asarray(query_embedding, dtype=np.float32).tolist(),
            n_results=total if metadata_filter else min(top_k, total),
            include=["documents", "metadatas", "distances"],
        )
        results = []
        for doc, raw, dist in zip(
            found["documents"][0], found["metadatas"][0], found["distances"][0], strict=True
        ):
            meta = self._decode(raw, doc)
            if metadata_filter and not metadata_filter.matches(meta):
                continue
            results.append(
                SearchResult(
                    text=doc,
                    source=meta.get("source", "unknown"),
                    chunk_id=int(meta.get("chunk_id", 0)),
                    score=1.0 - dist,  # cosine distance → similarity
                    metadata=meta,
                )
            )
            if len(results) >= top_k:
                break
        return results

    def delete(self, source: str) -> int:
        ids = self._collection.get(where={"source": source}, include=[])["ids"]
        if ids:
            self._collection.delete(ids=ids)
            self._changes += 1
        return len(ids)

    def clear(self) -> None:
        self._client.delete_collection(self._collection_name)
        self._collection = self._create_collection()
        self._changes += 1

    @property
    def count(self) -> int:
        return self._collection.count()

    @property
    def is_ready(self) -> bool:
        return self.count > 0

    @property
    def version(self) -> tuple[int, int]:
        return self._changes, self.count

    def get_all_metadata(self) -> list[dict[str, Any]]:
        found = self._collection.get(include=["documents", "metadatas"])
        return [
            self._decode(meta, doc)
            for doc, meta in zip(found["documents"], found["metadatas"], strict=True)
        ]

    def get_sources(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for m in self.get_all_metadata():
            src = m.get("source", "unknown")
            counts[src] = counts.get(src, 0) + 1
        return counts

    def is_document_indexed(self, doc_hash: str) -> bool:
        return bool(self._collection.get(where={"doc_hash": doc_hash}, limit=1, include=[])["ids"])
