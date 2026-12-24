"""
Tests — Core Backend Modules
"""

from __future__ import annotations

import pytest


# ── Config ────────────────────────────────────────────────────────────────────
def test_settings_defaults():
    from backend.config.settings import Settings

    s = Settings()
    assert s.app_name == "CyberMind"
    assert s.embedding_model == "all-MiniLM-L6-v2"
    assert s.vectorstore_backend in {"faiss", "chroma"}
    assert s.llm_provider in {
        "auto",
        "ollama",
        "openrouter",
        "openai",
        "anthropic",
        "gemini",
        "huggingface",
    }
    assert 0 < s.bm25_weight + s.dense_weight <= 2.0
    assert s.chunk_size > 0
    assert s.chunk_overlap < s.chunk_size


def test_settings_singleton():
    from backend.config.settings import get_settings

    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


# ── Embeddings ────────────────────────────────────────────────────────────────
def test_embedding_fallback():
    """TF-IDF fallback should always work even without sentence-transformers."""
    from backend.embeddings.sentence_transformer import SentenceTransformerEmbedding

    emb = SentenceTransformerEmbedding.__new__(SentenceTransformerEmbedding)
    emb._model = None
    emb._dim = 384
    emb._model_name = "test"

    vecs = emb._fallback_embed(["hello world", "cyber threat intelligence"])
    assert vecs.shape[0] == 2
    assert vecs.shape[1] > 0


def test_embedding_factory():
    from backend.embeddings.factory import create_embeddings

    emb = create_embeddings()
    assert emb is not None
    assert emb.dimension > 0


# ── Chunking ──────────────────────────────────────────────────────────────────
def test_semantic_chunker_basic():
    from backend.ingestion.chunker import SemanticChunker

    chunker = SemanticChunker(chunk_size=200, chunk_overlap=50)
    text = (
        "APT29 used SUNBURST malware to compromise SolarWinds supply chain. "
        "The attack lasted for months undetected. Multiple US government agencies were affected. "
        "The threat actor employed lateral movement techniques. "
        "Exfiltration occurred via encrypted channels using TEARDROP dropper. "
        "CVE-2020-10148 was exploited during the initial phase."
    )
    chunks = chunker.chunk_text(text, source="test.pdf")
    assert len(chunks) >= 1
    for c in chunks:
        assert c.text
        assert c.source == "test.pdf"
        assert isinstance(c.chunk_id, int)


def test_semantic_chunker_overlap():
    from backend.ingestion.chunker import SemanticChunker

    chunker = SemanticChunker(chunk_size=100, chunk_overlap=30)
    text = ". ".join([f"Sentence number {i} about cyber threat intelligence" for i in range(20)])
    chunks = chunker.chunk_text(text, source="doc.txt")
    assert len(chunks) >= 2


def test_parent_child_chunking():
    from backend.ingestion.chunker import SemanticChunker

    chunker = SemanticChunker(parent_chunk_size=500, child_chunk_size=150)
    text = ". ".join(
        [f"Threat actor sentence {i} with more text about APT activity" for i in range(30)]
    )
    parents, children = chunker.chunk_parent_child(text, source="doc.txt")
    assert len(parents) >= 1
    assert len(children) >= len(parents)
    for child in children:
        assert child.parent_chunk_id is not None


# ── Metadata Extractor ────────────────────────────────────────────────────────
def test_metadata_extractor():
    from backend.ingestion.metadata_extractor import extract_metadata

    text = (
        "APT28 used CVE-2021-40444 to deliver Emotet malware via spear-phishing. "
        "Lateral movement was observed using T1021.001. "
        "Cobalt Strike beacon was deployed for command and control."
    )
    meta = extract_metadata(text, source="test.pdf")
    assert "cves" in meta
    assert any("CVE-2021-40444" in c for c in meta["cves"])
    assert "attack_techniques" in meta
    assert len(meta["threat_actors"]) > 0


# ── IOC Extractor ─────────────────────────────────────────────────────────────
def test_ioc_extractor_basic():
    from backend.extraction.ioc_extractor import IOCExtractor

    extractor = IOCExtractor()
    text = (
        "The attacker connected from 192.168.1.100 to malicious.example.com. "
        "The file had SHA256: a3f5b2c8d9e1f4a7b6c3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4e3f2a1. "
        "CVE-2021-34527 was exploited. "
        "Emotet and TrickBot were used by APT28. "
        "C2: http://evil-c2[.]com/callback"
    )
    iocs = extractor.extract(text)
    assert "IP Address" in iocs
    assert "CVE ID" in iocs
    assert "Threat Actor" in iocs
    assert "Malware" in iocs
    assert "SHA256 Hash" in iocs


def test_ioc_extractor_from_chunks():
    from backend.extraction.ioc_extractor import IOCExtractor

    extractor = IOCExtractor()
    chunks = [
        {"text": "APT28 exploited CVE-2020-1234 via spear-phishing from 10.0.0.1"},
        {"text": "Cobalt Strike beacon at 172.16.0.1. Lateral movement via T1021."},
    ]
    iocs = extractor.extract_from_chunks(chunks)
    assert isinstance(iocs, dict)
    assert "IP Address" in iocs


def test_ioc_to_flat_list():
    from backend.extraction.ioc_extractor import IOCExtractor

    extractor = IOCExtractor()
    iocs = {"CVE ID": ["CVE-2021-1234"], "IP Address": ["1.2.3.4"]}
    flat = extractor.to_flat_list(iocs)
    assert len(flat) == 2
    assert all("type" in r and "value" in r for r in flat)


# ── VectorStore ───────────────────────────────────────────────────────────────
def test_faiss_store_lifecycle(tmp_path):
    import numpy as np

    from backend.vectorstore.faiss_store import FAISSVectorStore

    store = FAISSVectorStore(index_dir=str(tmp_path), dimension=8)
    assert store.count == 0
    assert not store.is_ready

    texts = ["APT28 used phishing", "CVE-2021-40444 exploit", "Cobalt Strike beacon"]
    embeddings = np.random.rand(3, 8).astype(np.float32)
    metas = [{"text": t, "source": "test.pdf", "chunk_id": i} for i, t in enumerate(texts)]

    total = store.add(texts, embeddings, metas)
    assert total == 3
    assert store.is_ready

    q_emb = np.random.rand(1, 8).astype(np.float32)
    results = store.search(q_emb, top_k=2)
    assert len(results) <= 2
    for r in results:
        assert r.text
        assert r.source


def test_faiss_metadata_persistence(tmp_path):
    import numpy as np

    from backend.vectorstore.faiss_store import FAISSVectorStore

    store = FAISSVectorStore(index_dir=str(tmp_path), dimension=8)
    texts = ["test chunk"]
    embeddings = np.random.rand(1, 8).astype(np.float32)
    metas = [{"text": "test chunk", "source": "test.txt", "chunk_id": 0}]
    store.add(texts, embeddings, metas)

    # Reload from disk
    store2 = FAISSVectorStore(index_dir=str(tmp_path), dimension=8)
    assert store2.count == 1


def test_faiss_sources():
    import tempfile

    import numpy as np

    from backend.vectorstore.faiss_store import FAISSVectorStore

    with tempfile.TemporaryDirectory() as tmp:
        store = FAISSVectorStore(index_dir=tmp, dimension=4)
        embeddings = np.random.rand(3, 4).astype(np.float32)
        metas = [
            {"text": "chunk 1", "source": "doc_a.pdf", "chunk_id": 0},
            {"text": "chunk 2", "source": "doc_a.pdf", "chunk_id": 1},
            {"text": "chunk 3", "source": "doc_b.pdf", "chunk_id": 0},
        ]
        store.add(["chunk 1", "chunk 2", "chunk 3"], embeddings, metas)
        sources = store.get_sources()
        assert sources.get("doc_a.pdf") == 2
        assert sources.get("doc_b.pdf") == 1


# ── VectorStore Factory ───────────────────────────────────────────────────────
def test_vector_store_factory_faiss(tmp_path):
    from backend.vectorstore.factory import create_vector_store

    store = create_vector_store(backend="faiss", dimension=4, index_dir=str(tmp_path))
    assert store is not None


# ── Query Expansion ───────────────────────────────────────────────────────────
def test_query_expansion_abbreviations():
    from backend.rag.query_expansion import expand_query

    expanded = expand_query("What TTPs did APT28 use with CVE?")
    assert "Tactics" in expanded or "APT" in expanded or "CVE" in expanded


def test_query_expansion_no_change():
    from backend.rag.query_expansion import expand_query

    query = "What did the threat actor do?"
    result = expand_query(query)
    assert result  # Should still return something


# ── Hybrid Search RRF ─────────────────────────────────────────────────────────
def test_rrf_merging():
    from backend.rag.hybrid_search import reciprocal_rank_fusion
    from backend.vectorstore.base import SearchResult

    list_a = [
        SearchResult(text="doc1", source="a.pdf", chunk_id=0, score=0.9),
        SearchResult(text="doc2", source="b.pdf", chunk_id=0, score=0.7),
    ]
    list_b = [
        SearchResult(text="doc2", source="b.pdf", chunk_id=0, score=0.85),
        SearchResult(text="doc3", source="c.pdf", chunk_id=0, score=0.5),
    ]
    merged = reciprocal_rank_fusion([list_a, list_b], top_k=3)
    assert len(merged) <= 3
    # doc2 appears in both lists so should have higher RRF score
    result_keys = [f"{r.source}_{r.chunk_id}" for r in merged]
    assert "b.pdf_0" in result_keys


# ── Evaluator ─────────────────────────────────────────────────────────────────
def test_evaluator_metrics():
    from backend.evaluation.evaluator import RAGEvaluator

    # Test static methods directly
    assert RAGEvaluator._keyword_coverage("CVE and APT28 exploited", ["CVE", "APT28"]) == 1.0
    assert RAGEvaluator._keyword_coverage("nothing here", ["CVE"]) == 0.0
    assert RAGEvaluator._precision_at_k([1, 0, 1, 0], 4) == 0.5
    assert RAGEvaluator._mrr([0, 0, 1]) == pytest.approx(1.0 / 3)
    # >= 30 words → full length quality (1.0); 10–29 words → 0.5; < 10 words → 0.0
    assert RAGEvaluator._length_quality(" ".join(f"word{i}" for i in range(35))) == 1.0
    assert RAGEvaluator._length_quality(" ".join(f"word{i}" for i in range(15))) == 0.5
    assert RAGEvaluator._length_quality("short") == 0.0


# ── Document Processor ────────────────────────────────────────────────────────
def test_document_processor_txt():
    from backend.ingestion.processor import DocumentProcessor

    proc = DocumentProcessor()
    text = b"APT28 exploited CVE-2021-40444. Lateral movement via T1021.001."
    result = proc.process_file(text, "report.txt")
    assert "APT28" in result
    assert len(result) > 10


# ── Knowledge Graph ───────────────────────────────────────────────────────────
def test_knowledge_graph_build():
    from backend.knowledge_graph.graph import KnowledgeGraph

    kg = KnowledgeGraph()
    iocs = {
        "Threat Actor": ["APT28"],
        "Malware": ["Emotet"],
        "CVE ID": ["CVE-2021-40444"],
        "MITRE ATT&CK": ["T1566"],
    }
    kg.add_from_iocs(iocs, source_doc="report.pdf")
    stats = kg.get_stats()
    assert stats.get("total_nodes", 0) >= 4


def test_knowledge_graph_to_dict():
    from backend.knowledge_graph.graph import KnowledgeGraph

    kg = KnowledgeGraph()
    kg.add_node("actor:APT28", "threat_actor", label="APT28")
    kg.add_node("malware:Emotet", "malware", label="Emotet")
    kg.add_edge("actor:APT28", "malware:Emotet", "uses")
    data = kg.to_dict()
    assert len(data["nodes"]) == 2
    assert len(data["edges"]) == 1
