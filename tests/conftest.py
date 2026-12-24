"""Shared fixtures: a full component stack with no network, model download or GPU."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.bootstrap import build_components  # noqa: E402
from backend.config.settings import Settings  # noqa: E402
from backend.embeddings.sentence_transformer import SentenceTransformerEmbedding  # noqa: E402
from backend.llm.base import LLMProtocol, LLMResponse  # noqa: E402
from backend.rag.reranker import CrossEncoderReranker  # noqa: E402

PDFS = ROOT / "pdfs"
APT44 = "CyberMind_Simulated_APT44_Threat_Report.pdf"


class HashedEmbeddings(SentenceTransformerEmbedding):
    """The app's own offline fallback: deterministic and instant."""

    def _load_model(self) -> None:
        pass


class FakeLLM(LLMProtocol):
    """Scripted LLM that records the prompts it receives."""

    provider_name = "Fake"
    model_name = "fake-1"

    def __init__(self, reply: str = "APT44 used ViperRAT [Source: x, Chunk #0]."):
        self.reply = reply
        self.error = ""
        self.calls: list = []

    def generate(self, messages, temperature=0.2, max_tokens=4096):
        self.calls.append(messages)
        self.last_error = self.error
        return LLMResponse(text=self.reply, provider="fake", model=self.model_name)

    def stream(self, messages, temperature=0.2, max_tokens=4096):
        self.calls.append(messages)
        self.last_error = ""
        for word in self.reply.split(" "):
            yield word + " "
        self.last_error = self.error

    def is_available(self):
        return not self.error


class FakeCrossEncoder:
    """Scores a pair by the number of shared words, as raw logits."""

    def predict(self, pairs, **_):
        return np.array(
            [len(set(q.lower().split()) & set(t.lower().split())) - 3.0 for q, t in pairs]
        )


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """No test may load the real reranker or talk to a real LLM by accident."""

    def load(self):
        self._model = FakeCrossEncoder()
        return True

    monkeypatch.setattr(CrossEncoderReranker, "load", load)


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        llm_provider="auto",
        vectorstore_backend="faiss",
        vectorstore_path=str(tmp_path / "index"),
    )


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def make_components(settings, llm):
    """Building twice with the same settings simulates an app restart."""

    def make(**overrides):
        return build_components(
            settings.model_copy(update=overrides), embeddings=HashedEmbeddings(), llm=llm
        )

    return make


@pytest.fixture
def comps(make_components):
    return make_components()


@pytest.fixture
def loaded(comps):
    """Components with every bundled sample report indexed."""
    for pdf in sorted(PDFS.glob("*.pdf")):
        comps.doc_service.ingest_file(pdf.read_bytes(), pdf.name)
    return comps
