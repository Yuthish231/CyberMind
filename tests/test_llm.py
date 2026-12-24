"""LLM adapters against a local fake server / stub clients (no real API calls)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from backend.config.settings import Settings
from backend.llm.anthropic_llm import AnthropicLLM
from backend.llm.base import Message
from backend.llm.factory import create_llm
from backend.llm.gemini_llm import GeminiLLM
from backend.llm.huggingface import HuggingFaceLLM
from backend.llm.ollama import OllamaLLM
from backend.llm.openrouter import OpenRouterLLM

CHAT = [
    Message("system", "be brief"),
    Message("user", "hi"),
    Message("assistant", "hello"),
    Message("user", "question?"),
]


@pytest.fixture
def server():
    """Replies with server.reply (status, list of lines) and records requests."""

    class Handler(BaseHTTPRequestHandler):
        def _send(self):
            size = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(size)) if size else None
            httpd.requests.append((self.path, dict(self.headers), body))
            status, lines = httpd.reply
            self.send_response(status)
            self.end_headers()
            self.wfile.write("\n".join(lines).encode())

        do_GET = do_POST = _send

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    httpd.requests = []
    httpd.url = f"http://127.0.0.1:{httpd.server_port}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd
    httpd.shutdown()


# ── Ollama ────────────────────────────────────────────────────────────────────
def test_ollama_sends_options_where_ollama_reads_them(server):
    server.reply = (200, ['{"message": {"content": "answer"}, "eval_count": 3}'])
    out = OllamaLLM(server.url, "mistral").generate(CHAT, temperature=0.1, max_tokens=50)
    assert (out.text, out.tokens_used) == ("answer", 3)
    _, _, body = server.requests[-1]
    assert body["options"]["temperature"] == 0.1 and body["options"]["num_predict"] == 50
    assert body["options"]["num_ctx"] >= 8192
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "user"]


def test_ollama_stream_and_mid_stream_error(server):
    server.reply = (
        200,
        ['{"message": {"content": "a"}}', "", "junk", '{"error": "out of memory"}'],
    )
    llm = OllamaLLM(server.url)
    assert list(llm.stream(CHAT)) == ["a"]
    assert llm.last_error == "out of memory"


def test_ollama_needs_the_model_to_be_pulled(server):
    server.reply = (200, ['{"models": [{"name": "mistral:latest"}]}'])
    assert OllamaLLM(server.url, "mistral").is_available()
    other = OllamaLLM(server.url, "llama3")
    assert not other.is_available()
    assert "ollama pull llama3" in other.last_error


def test_ollama_status_is_cached(server):
    server.reply = (200, ['{"models": []}'])
    llm = OllamaLLM(server.url)
    for _ in range(5):
        llm.is_available()
    assert len(server.requests) == 1


# ── OpenRouter ────────────────────────────────────────────────────────────────
def test_openrouter_requires_a_key():
    llm = OpenRouterLLM(api_key="")
    assert not llm.is_available()
    assert list(llm.stream(CHAT)) == [] and "API_KEY" in llm.last_error


def test_openrouter_stream(server, monkeypatch):
    monkeypatch.setattr(OpenRouterLLM, "API_URL", server.url)
    server.reply = (
        200,
        [
            ": OPENROUTER PROCESSING",
            'data: {"choices": [{"delta": {"role": "assistant", "content": null}}]}',
            'data: {"choices": [{"delta": {"content": "ok"}}]}',
            'data: {"choices": []}',
            "data: [DONE]",
            'data: {"choices": [{"delta": {"content": "late"}}]}',
        ],
    )
    llm = OpenRouterLLM(api_key="k")
    assert list(llm.stream(CHAT)) == ["ok"] and llm.last_error == ""
    assert server.requests[-1][1]["Authorization"] == "Bearer k"


@pytest.mark.parametrize("reply", [(429, ["rate limited"]), (200, ['{"error": {"message": "x"}}'])])
def test_openrouter_errors_are_reported(server, monkeypatch, reply):
    monkeypatch.setattr(OpenRouterLLM, "API_URL", server.url)
    server.reply = reply
    llm = OpenRouterLLM(api_key="k")
    assert llm.generate(CHAT).text == "" and llm.last_error


# ── Gemini ────────────────────────────────────────────────────────────────────
def test_gemini_request_shape_and_errors():
    pytest.importorskip("google.genai")
    llm = GeminiLLM(api_key="k")
    seen = {}

    def ok(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(text="answer")

    llm._client = SimpleNamespace(models=SimpleNamespace(generate_content=ok))
    assert llm.generate(CHAT).text == "answer"
    assert seen["config"].system_instruction == "be brief"
    assert [c["role"] for c in seen["contents"]] == ["user", "model", "user"]

    def fail(**_):
        raise RuntimeError("404 NOT_FOUND\n model gone")

    llm._client = SimpleNamespace(models=SimpleNamespace(generate_content_stream=fail))
    assert list(llm.stream(CHAT)) == []
    assert llm.last_error == "404 NOT_FOUND model gone"


# ── Anthropic ─────────────────────────────────────────────────────────────────
def test_anthropic_skips_thinking_blocks_and_sampling_parameters():
    llm = AnthropicLLM(api_key="")
    seen = {}

    def create(**kwargs):
        seen.update(kwargs)
        blocks = [
            SimpleNamespace(type="thinking", thinking="hmm"),
            SimpleNamespace(type="text", text="answer"),
        ]
        return SimpleNamespace(content=blocks, usage=None)

    llm._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    assert llm.generate(CHAT, temperature=0.2).text == "answer"
    assert "temperature" not in seen and seen["system"] == "be brief"
    assert [m["role"] for m in seen["messages"]] == ["user", "assistant", "user"]


# ── HuggingFace ───────────────────────────────────────────────────────────────
def test_huggingface_prompt_keeps_the_question():
    prompt = HuggingFaceLLM._messages_to_prompt(
        [Message("system", "s"), Message("user", "context " * 2000 + "User Query: what is APT44?")]
    )
    assert len(prompt) < 2000 and prompt.endswith("User Query: what is APT44?")


# ── Factory ───────────────────────────────────────────────────────────────────
def test_auto_without_any_provider_is_offline(monkeypatch):
    monkeypatch.setattr("backend.llm.factory.AUTO_ORDER", ("ollama", "openrouter", "gemini"))
    llm = create_llm(settings=Settings(_env_file=None, ollama_url="http://127.0.0.1:9"))
    assert llm.provider_name == "Offline" and not llm.is_available()


@pytest.mark.parametrize("provider", ["gemini", "openai", "anthropic", "openrouter"])
def test_missing_key_does_not_crash_startup(provider):
    llm = create_llm(settings=Settings(_env_file=None, llm_provider=provider))
    assert not llm.is_available()
    assert llm.generate(CHAT).text == "" and "API_KEY" in llm.last_error
