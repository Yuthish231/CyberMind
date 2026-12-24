"""Monkey tests: random and hostile input to the parsers, pipeline and API."""

import random
import time

import pytest
from fastapi.testclient import TestClient

from backend.api import main
from backend.extraction import ioc_extractor
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.processor import DocumentError, DocumentProcessor
from backend.rag.query_expansion import expand_query
from tests.conftest import PDFS

ALPHABET = "aZ09 .,:;/\\-_[](){}<>@#$%&*'\"\n\t|=+~`^é中💥\x00\u202e\u2011"
SNIPPETS = [
    "hxxp://", "[.]", "CVE-2021-", "CVSS", "10.0", "C:\\", "HKLM\\", "/etc/", "::", "APT", "T1059",
    "Threat Actor", "Malware:", "rule x {", "mutex", "bc1", "f" * 64, "1.2.3.4", "a@b.co", "<img>",
]  # fmt: skip


def random_text(rng, size):
    return "".join(
        rng.choice(SNIPPETS) if rng.random() < 0.2 else rng.choice(ALPHABET) for _ in range(size)
    )


@pytest.fixture(autouse=True)
def _no_spacy(monkeypatch):
    monkeypatch.setattr(ioc_extractor, "_load_spacy", lambda: None)


@pytest.mark.parametrize("seed", range(5))
def test_random_text(seed):
    rng = random.Random(seed)
    for _ in range(60):
        text = random_text(rng, rng.randint(0, 600))
        for values in IOCExtractor().extract(text).values():
            assert values == sorted(set(values)) and all(v.strip() for v in values)
        size = rng.randint(20, 300)
        chunks = SemanticChunker(size, rng.randint(0, size - 1)).chunk_text(text, "x")
        assert all(0 < len(c.text) <= size for c in chunks)
        assert "".join(text.split()) == "" or chunks
        expand_query(text)


def test_random_files():
    rng = random.Random(0)
    pdf = (PDFS / "Threat_Report_Phishing_Campaign.pdf").read_bytes()
    processor = DocumentProcessor()
    for i in range(40):
        data = bytearray(pdf if i % 2 else rng.randbytes(rng.randint(0, 500)))
        for _ in range(rng.randint(0, 30)):
            if data:
                data[rng.randrange(len(data))] = rng.randrange(256)
        data = data[: rng.randint(0, len(data))] if rng.random() < 0.3 else data
        try:
            assert processor.process_file(bytes(data), rng.choice(["a.pdf", "a.txt", "a.md"]))
        except DocumentError as exc:
            assert str(exc)


@pytest.mark.parametrize(
    "text",
    ["a" * 100_000, "a." * 50_000, "1." * 50_000, "C:\\" + "a " * 50_000, "x@" * 50_000, "x@y." * 25_000, "a-" * 50_000 + ".com",
     "[" * 100_000, ":" * 100_000, "Threat Actor " * 8_000, "Aa" * 50_000, "/etc" * 25_000,
     "CVSS " * 20_000, "hxxp" * 25_000, "mutex " * 16_000, "rule a" * 16_000, "- " * 50_000],
)  # fmt: skip
def test_no_catastrophic_regex(text):
    """A crafted report must not hang extraction (ReDoS)."""
    start = time.perf_counter()
    IOCExtractor().extract(text)
    DocumentProcessor()._clean_text(text)
    assert time.perf_counter() - start < 5


def test_random_api_requests(comps, monkeypatch):
    monkeypatch.setattr(main, "build_components", lambda: comps)
    rng = random.Random(1)
    values = [
        None,
        "",
        " ",
        "x" * 9000,
        0,
        -1,
        3,
        10**20,
        True,
        [],
        {},
        [{}],
        "💥\x00",
        "../a",
        1.5,
    ]
    fields = {
        "/api/chat": ["query", "history", "top_k"],
        "/api/ioc/extract": ["text", "from_all_documents"],
        "/api/summary": ["max_chunks", "template"],
    }
    with TestClient(main.app, raise_server_exceptions=False) as client:
        for i in range(250):
            path = rng.choice(list(fields))
            body = {f: rng.choice(values) for f in fields[path] if rng.random() < 0.7}
            if i % 25 == 0:
                name = rng.choice(["a.txt", "a.pdf", "../../b.txt", "💥.md", "x"])
                files = {"file": (name, random_text(rng, 200).encode())}
                response = client.post("/api/documents/upload", files=files)
            else:
                response = client.post(path, json=body)
            assert response.status_code < 500, (path, body, response.text)
