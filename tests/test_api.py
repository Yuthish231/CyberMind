"""REST API tests (in-process, fake LLM)."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from backend.api import main
from tests.conftest import APT44, PDFS


@pytest.fixture
def client(comps, monkeypatch):
    monkeypatch.setattr(main, "build_components", lambda: comps)
    with TestClient(main.app, raise_server_exceptions=False) as c:
        yield c


def upload(client, data=b"APT28 used Emotet and CVE-2021-40444.", name="a.txt"):
    return client.post("/api/documents/upload", files={"file": (name, data)})


def test_full_workflow(client):
    assert client.get("/api/health").json()["vector_store_ready"] is False

    body = upload(client, (PDFS / APT44).read_bytes(), APT44).json()
    assert body["filename"] == APT44 and body["chunks_created"] >= 3
    assert upload(client, (PDFS / APT44).read_bytes(), APT44).json()["was_duplicate"] is True

    health = client.get("/api/health").json()
    assert (health["documents_indexed"], health["chunks_indexed"]) == (1, body["total_chunks"])
    assert client.get("/api/documents").json() == {APT44: body["total_chunks"]}

    chat = client.post(
        "/api/chat",
        json={
            "query": "What did APT44 deploy?",
            "history": [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "hello"},
            ],
            "top_k": 2,
        },
    ).json()
    assert len(chat["sources"]) == 2 and chat["sources"][0]["source"] == APT44
    assert 0 <= chat["confidence"] <= 1

    iocs = client.post("/api/ioc/extract", json={"from_all_documents": True}).json()
    assert "APT44" in iocs["iocs"]["Threat Actor"] and iocs["threat_graph"]["edges"]

    summary = client.post("/api/summary", json={"template": "threat_summary"}).json()
    assert summary["chunks_analyzed"] == body["total_chunks"]
    assert client.get("/api/knowledge-graph").json()["stats"]["total_nodes"] > 0

    assert client.delete("/api/documents").status_code == 200
    assert client.get("/api/documents").json() == {}
    assert client.get("/api/knowledge-graph").json()["stats"]["total_nodes"] == 0


@pytest.mark.parametrize(
    ("data", "name"),
    [(b"", "a.txt"), (b"MZ", "a.exe"), (b"junk", "a.pdf"), (b"x", "noextension")],
)
def test_bad_uploads_are_client_errors(client, data, name):
    response = upload(client, data, name)
    assert response.status_code == 400 and response.json()["detail"]


def test_oversized_upload(client, comps):
    comps.settings.max_upload_size_mb = 0
    assert "too large" in upload(client).json()["detail"]


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/api/chat", {"query": "   "}, 422),
        ("/api/chat", {}, 422),
        ("/api/chat", {"query": "x", "top_k": 0}, 422),
        ("/api/chat", {"query": "x", "history": [{"foo": "bar"}]}, 422),
        ("/api/chat", {"query": "x", "history": [{"role": "system", "content": "x"}]}, 422),
        ("/api/ioc/extract", {}, 400),
        ("/api/ioc/extract", {"text": "  "}, 400),
        ("/api/summary", {}, 400),  # nothing indexed
        ("/api/summary", {"max_chunks": 0}, 422),
    ],
)
def test_invalid_requests(client, path, body, status):
    assert client.post(path, json=body).status_code == status


@pytest.mark.parametrize("template", ["../requirements", "..\\requirements", "nope", "/etc/passwd"])
def test_summary_template_cannot_read_other_files(client, template):
    upload(client)
    assert client.post("/api/summary", json={"template": template}).status_code == 400


def test_ioc_requests_are_independent(client):
    client.post("/api/ioc/extract", json={"text": "APT28 used Emotet"})
    body = client.post("/api/ioc/extract", json={"text": "FIN7 only"}).json()
    assert [n["label"] for n in body["threat_graph"]["nodes"]] == ["FIN7"]


def test_cors_never_allows_credentials(client):
    headers = client.get("/api/health", headers={"Origin": "https://evil.example"}).headers
    assert headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in headers


def test_slow_answer_does_not_block_other_requests(client, comps, monkeypatch):
    upload(client)
    started, release = threading.Event(), threading.Event()
    original = comps.llm.generate

    def slow(*args, **kwargs):
        started.set()
        release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(comps.llm, "generate", slow)
    chat = threading.Thread(
        target=client.post, args=("/api/chat",), kwargs={"json": {"query": "x"}}
    )
    chat.start()
    try:
        assert started.wait(5)
        t0 = time.monotonic()
        assert client.get("/api/health").status_code == 200
        assert time.monotonic() - t0 < 2
    finally:
        release.set()
        chat.join()


def test_concurrent_uploads_keep_everything(client):
    threads = [
        threading.Thread(target=upload, args=(client, f"Emotet variant {i}.".encode(), f"{i}.txt"))
        for i in range(12)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(client.get("/api/documents").json()) == 12
