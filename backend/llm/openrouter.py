"""
OpenRouter LLM Backend
Needs a (free) API key; the default model routes to OpenRouter's free models.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Generator

import requests

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class OpenRouterLLM(LLMProtocol):
    """OpenRouter API backend."""

    API_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, api_key: str = "", model: str = "openrouter/free", timeout: int = 45):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        if not api_key:
            self.last_error = "CYBERMIND_OPENROUTER_API_KEY is not set"

    def _post(
        self, messages: list[Message], temperature: float, max_tokens: int, stream: bool
    ) -> requests.Response:
        resp = requests.post(
            self.API_URL,
            json={
                "model": self._model,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": stream,
            },
            headers={
                "HTTP-Referer": "https://github.com/cybermind-threat-intel",
                "X-Title": "CyberMind",
                "Authorization": f"Bearer {self._api_key}",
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
        empty = LLMResponse(text="", provider="openrouter", model=self._model)
        if not self._api_key:
            return empty
        self.last_error = ""
        try:
            data = self._post(messages, temperature, max_tokens, stream=False).json()
            if data.get("error"):
                raise RuntimeError(data["error"].get("message", data["error"]))
            return LLMResponse(
                text=data["choices"][0]["message"].get("content") or "",
                provider="openrouter",
                model=self._model,
                tokens_used=(data.get("usage") or {}).get("total_tokens", 0),
            )
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("OpenRouter error: %s", self.last_error)
            return empty

    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        if not self._api_key:
            return
        self.last_error = ""
        try:
            with self._post(messages, temperature, max_tokens, stream=True) as resp:
                for raw in resp.iter_lines():
                    line = raw.decode("utf-8", errors="replace")
                    if not line.startswith("data:"):
                        continue  # blank lines and ": OPENROUTER PROCESSING" comments
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):
                        raise RuntimeError(chunk["error"].get("message", chunk["error"]))
                    choices = chunk.get("choices") or [{}]
                    content = (choices[0].get("delta") or {}).get("content")
                    if content:
                        yield content
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("OpenRouter stream error: %s", self.last_error)

    @property
    def provider_name(self) -> str:
        return "OpenRouter"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return bool(self._api_key)
