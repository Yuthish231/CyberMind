"""
Vector Store
Embeds text chunks using sentence-transformers and indexes them with FAISS.
Includes document deduplication to prevent duplicate indexing.
"""

import os
import json
import hashlib
import pickle
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set

# ── Optional imports ──────────────────────────────────────────────────────────
try:
    from sentence_transformers import SentenceTransformer
    ST_AVAILABLE = True
except ImportError:
    ST_AVAILABLE = False

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False


INDEX_DIR  = Path("data/faiss_index")
INDEX_FILE = INDEX_DIR / "index.faiss"
META_FILE  = INDEX_DIR / "metadata.pkl"
DOCS_FILE  = INDEX_DIR / "indexed_docs.pkl"  # NEW: track which docs are indexed

MODEL_NAME = "all-MiniLM-L6-v2"     # fast, high-quality 384-dim embeddings
TOP_K      = 5                        # default retrieval count


class VectorStore:
    """
    Wraps sentence-transformers + FAISS for semantic chunk retrieval.
    Includes document deduplication to prevent re-indexing same documents.
    Falls back to TF-IDF cosine similarity when libraries are unavailable.
    """

    def __init__(self):
        self._model:    Optional[Any] = None
        self._index:    Optional[Any] = None
        self._metadata: List[Dict]    = []   # parallel list of chunk dicts
        self._indexed_docs: Set[str]  = set()  # NEW: track document hashes
        self._loaded                  = False
        self._dim                     = 384

        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        self._init_model()
        self._try_load_index()

    # ── Model init ────────────────────────────────────────────────────────────
    def _init_model(self):
        if ST_AVAILABLE:
            try:
                self._model = SentenceTransformer(MODEL_NAME)
                self._dim   = self._model.get_sentence_embedding_dimension()
            except Exception as exc:
                print(f"[VectorStore] SentenceTransformer load failed: {exc}")
                self._model = None

    # ── Persist / restore ─────────────────────────────────────────────────────
    def _try_load_index(self):
        if FAISS_AVAILABLE and INDEX_FILE.exists() and META_FILE.exists():
            try:
                self._index    = faiss.read_index(str(INDEX_FILE))
                with open(META_FILE, "rb") as f:
                    self._metadata = pickle.load(f)
                # NEW: Load document tracking set
                if DOCS_FILE.exists():
                    with open(DOCS_FILE, "rb") as f:
                        self._indexed_docs = pickle.load(f)
                self._loaded = True
            except Exception as exc:
                print(f"[VectorStore] Could not load saved index: {exc}")

    def _save_index(self):
        if FAISS_AVAILABLE and self._index is not None:
            faiss.write_index(self._index, str(INDEX_FILE))
            with open(META_FILE, "wb") as f:
                pickle.dump(self._metadata, f)
            # NEW: Save document tracking set
            with open(DOCS_FILE, "wb") as f:
                pickle.dump(self._indexed_docs, f)

    # ── Public API ────────────────────────────────────────────────────────────
    
    def _compute_chunk_hash(self, chunks: List[Dict[str, Any]]) -> str:
        """Compute hash of chunk content to detect duplicate documents."""
        if not chunks:
            return ""
        # Combine all chunk texts into a single hash
        combined = "".join(c.get("text", "") for c in chunks)
        return hashlib.md5(combined.encode()).hexdigest()
    
    def is_document_indexed(self, chunks: List[Dict[str, Any]]) -> bool:
        """Check if a document (based on its chunks) is already indexed."""
        doc_hash = self._compute_chunk_hash(chunks)
        return doc_hash in self._indexed_docs
    
    def get_indexed_documents(self) -> Dict[str, int]:
        """Return mapping of source filenames to chunk counts."""
        doc_counts = {}
        for chunk in self._metadata:
            src = chunk.get("source", "unknown")
            doc_counts[src] = doc_counts.get(src, 0) + 1
        return doc_counts

    def add_chunks(self, chunks: List[Dict[str, Any]]) -> Tuple[int, bool]:
        """
        Embed and index a list of chunk dicts. 
        Returns (total_indexed_count, was_already_indexed).
        """
        if not chunks:
            return len(self._metadata), False

        # NEW: Check if document already indexed
        doc_hash = self._compute_chunk_hash(chunks)
        if doc_hash in self._indexed_docs:
            print(f"[VectorStore] Document already indexed (hash: {doc_hash[:8]}...)")
            return len(self._metadata), True  # Skip indexing, return True for "already indexed"
        
        texts = [c["text"] for c in chunks]
        embeddings = self._embed(texts)

        if FAISS_AVAILABLE:
            if self._index is None:
                self._index = faiss.IndexFlatIP(self._dim)   # inner-product = cosine on L2-normed vecs
            faiss.normalize_L2(embeddings)
            self._index.add(embeddings)
        else:
            # Store raw embeddings in metadata for brute-force fallback
            for i, chunk in enumerate(chunks):
                chunk["_emb"] = embeddings[i].tolist()

        self._metadata.extend(chunks)
        
        # NEW: Track this document as indexed
        self._indexed_docs.add(doc_hash)
        
        self._save_index()
        return len(self._metadata), False  # Return False for "newly indexed"

    def search(self, query: str, top_k: int = TOP_K) -> List[Dict[str, Any]]:
        """Return top-k most relevant chunks for a query."""
        if not self._metadata:
            return []

        q_emb = self._embed([query])   # shape (1, dim)

        if FAISS_AVAILABLE and self._index is not None:
            faiss.normalize_L2(q_emb)
            scores, indices = self._index.search(q_emb, min(top_k, len(self._metadata)))
            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx == -1:
                    continue
                chunk = dict(self._metadata[idx])
                chunk["score"] = float(score)
                results.append(chunk)
            return results
        else:
            return self._brute_force_search(q_emb[0], top_k)

    def clear(self):
        """Remove all indexed data."""
        self._index    = None
        self._metadata = []
        self._indexed_docs = set()  # NEW: Clear tracked documents
        self._loaded   = False
        for f in [INDEX_FILE, META_FILE, DOCS_FILE]:  # NEW: Also delete DOCS_FILE
            if f.exists():
                f.unlink()

    @property
    def total_chunks(self) -> int:
        return len(self._metadata)

    @property
    def is_ready(self) -> bool:
        return len(self._metadata) > 0

    # ── Internal helpers ──────────────────────────────────────────────────────
    def _embed(self, texts: List[str]) -> np.ndarray:
        if self._model is not None:
            return self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        else:
            return self._tfidf_embed(texts)

    def _tfidf_embed(self, texts: List[str]) -> np.ndarray:
        """Minimal TF-IDF bag-of-words fallback (no external deps)."""
        from collections import Counter, defaultdict
        import math

        def tokenise(t):
            return re.sub(r"[^a-z0-9 ]", " ", t.lower()).split()

        # Build vocab from stored metadata + new texts
        all_texts  = [c["text"] for c in self._metadata] + texts
        tokenised  = [tokenise(t) for t in all_texts]
        vocab      = sorted({w for toks in tokenised for w in toks})
        word2idx   = {w: i for i, w in enumerate(vocab)}
        N          = len(tokenised)

        df = defaultdict(int)
        for toks in tokenised:
            for w in set(toks):
                df[w] += 1

        def vec(toks):
            tf = Counter(toks)
            v  = np.zeros(len(vocab), dtype=np.float32)
            for w, c in tf.items():
                if w in word2idx:
                    idf      = math.log((N + 1) / (df[w] + 1)) + 1
                    v[word2idx[w]] = (1 + math.log(c)) * idf
            norm = np.linalg.norm(v)
            return v / norm if norm > 0 else v

        # Only embed the *new* texts (last len(texts) items)
        return np.stack([vec(tokenised[-(len(texts)-i)]) for i in range(len(texts))])

    def _brute_force_search(self, q_emb: np.ndarray, top_k: int) -> List[Dict]:
        scored = []
        for chunk in self._metadata:
            emb   = np.array(chunk.get("_emb", []), dtype=np.float32)
            if emb.size == 0:
                continue
            score = float(np.dot(q_emb, emb))
            scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for score, chunk in scored[:top_k]:
            c = dict(chunk)
            c["score"] = score
            c.pop("_emb", None)
            results.append(c)
        return results


import re  # needed for _tfidf_embed
