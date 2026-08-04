"""
ChromaDB Vector Store Implementation
Native metadata filtering, no FAISS dependency needed.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from backend.vectorstore.base import MetadataFilter, SearchResult, VectorStoreProtocol


class ChromaVectorStore(VectorStoreProtocol):
    """ChromaDB-backed vector store with native metadata filtering."""

    def __init__(self, collection_name: str = "cybermind", persist_dir: str = "./data/chroma"):
        self._collection_name = collection_name
        self._persist_dir = persist_dir
        self._client = None
        self._collection = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            self._client = chromadb.PersistentClient(
                path=self._persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )
        except ImportError:
            raise ImportError(
                "chromadb is required for ChromaVectorStore. "
                "Install with: pip install chromadb"
            )

    def add(
        self,
        texts: List[str],
        embeddings: np.ndarray,
        metadatas: List[Dict[str, Any]],
    ) -> int:
        ids = [
            f"{m.get('source', 'doc')}_{m.get('chunk_id', i)}"
            for i, m in enumerate(metadatas)
        ]
        # ChromaDB requires metadata values to be str/int/float/bool
        clean_metas = []
        for meta in metadatas:
            clean = {}
            for k, v in meta.items():
                if k == "text":
                    continue  # stored as document
                if isinstance(v, list):
                    clean[k] = ",".join(str(x) for x in v)
                elif isinstance(v, (str, int, float, bool)):
                    clean[k] = v
                else:
                    clean[k] = str(v)
            clean_metas.append(clean)

        self._collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings.tolist(),
            metadatas=clean_metas,
        )
        return self._collection.count()

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> List[SearchResult]:
        where = self._build_where(metadata_filter) if metadata_filter else None

        kwargs: dict = {
            "query_embeddings": query_embedding.tolist(),
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        results = self._collection.query(**kwargs)

        search_results = []
        if results and results["documents"]:
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                score = 1.0 - dist  # cosine distance → similarity
                search_results.append(SearchResult(
                    text=doc,
                    source=meta.get("source", "unknown"),
                    chunk_id=int(meta.get("chunk_id", 0)),
                    score=score,
                    metadata=meta,
                ))
        return search_results

    def delete(self, source: str) -> int:
        results = self._collection.get(where={"source": source})
        if results and results["ids"]:
            self._collection.delete(ids=results["ids"])
            return len(results["ids"])
        return 0

    def clear(self) -> None:
        if self._client:
            self._client.delete_collection(self._collection_name)
            self._collection = self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )

    @property
    def count(self) -> int:
        return self._collection.count() if self._collection else 0

    @property
    def is_ready(self) -> bool:
        return self.count > 0

    def get_all_metadata(self) -> List[Dict[str, Any]]:
        if not self._collection or self.count == 0:
            return []
        results = self._collection.get(include=["documents", "metadatas"])
        metas = []
        for doc, meta in zip(results["documents"], results["metadatas"]):
            m = dict(meta)
            m["text"] = doc
            metas.append(m)
        return metas

    def get_sources(self) -> Dict[str, int]:
        metas = self.get_all_metadata()
        counts: Dict[str, int] = {}
        for m in metas:
            src = m.get("source", "unknown")
            counts[src] = counts.get(src, 0) + 1
        return counts

    @staticmethod
    def _build_where(filt: MetadataFilter) -> Optional[dict]:
        conditions = []
        if filt.source:
            conditions.append({"source": {"$eq": filt.source}})
        if filt.cve:
            conditions.append({"cves": {"$contains": filt.cve}})
        if filt.threat_actor:
            conditions.append({"threat_actors": {"$contains": filt.threat_actor}})
        if filt.malware_family:
            conditions.append({"malware_families": {"$contains": filt.malware_family}})
        if not conditions:
            return None
        if len(conditions) == 1:
            return conditions[0]
        return {"$and": conditions}
