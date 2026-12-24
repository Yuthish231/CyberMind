"""
Ollama LLM Backend
Local, free, no API key required.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Generator

import requests

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class OllamaLLM(LLMProtocol):
    """Ollama local LLM backend."""

    # Ollama silently truncates prompts longer than its context window, and its
    # default window is too small for retrieved report chunks.
    NUM_CTX = 8192
    max_input_chars = 20_000
    # The UI asks for the status on every rerun; do not probe the server each time.
    STATUS_TTL_S = 15.0

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "mistral",
        timeout: int = 60,
    ):
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._status: tuple[float, bool] | None = None

    def _post(
        self, messages: list[Message], temperature: float, max_tokens: int, stream: bool
    ) -> requests.Response:
        resp = requests.post(
            f"{self._base_url}/api/chat",
            json={
                "model": self._model,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
                "stream": stream,
                # Sampling options are only honoured inside "options".
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                    "num_ctx": self.NUM_CTX,
                },
            },
            timeout=self._timeout,
            stream=stream,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")
        return resp

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        self.last_error = ""
        try:
            data = self._post(messages, temperature, max_tokens, stream=False).json()
            return LLMResponse(
                text=(data.get("message") or {}).get("content", ""),
                provider="ollama",
                model=self._model,
                tokens_used=data.get("eval_count", 0),
            )
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Ollama error: %s", self.last_error)
            return LLMResponse(text="", provider="ollama", model=self._model)

    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        self.last_error = ""
        try:
            with self._post(messages, temperature, max_tokens, stream=True) as resp:
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):
                        raise RuntimeError(chunk["error"])
                    content = (chunk.get("message") or {}).get("content")
                    if content:
                        yield content
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Ollama stream error: %s", self.last_error)

    @property
    def provider_name(self) -> str:
        return "Ollama"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        """True when the server is up *and* the configured model is pulled."""
        now = time.monotonic()
        if self._status is None or now - self._status[0] > self.STATUS_TTL_S:
            self._status = (now, self._probe())
        return self._status[1]

    def _probe(self) -> bool:
        try:
            resp = requests.get(f"{self._base_url}/api/tags", timeout=3)
            resp.raise_for_status()
            names = [m.get("name", "") for m in resp.json().get("models", [])]
        except Exception:
            self.last_error = f"Ollama is not reachable at {self._base_url}"
            return False
        if self._model in names or f"{self._model}:latest" in names:
            return True
        self.last_error = f"model not pulled (run: ollama pull {self._model})"
        return False
