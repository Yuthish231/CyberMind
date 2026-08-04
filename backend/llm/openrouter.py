"""
OpenRouter LLM Backend
Free tier available (Minimax M2.5), optional API key for higher rate limits.
"""

from __future__ import annotations

from typing import Generator, List

import requests

from backend.llm.base import LLMProtocol, LLMResponse, Message


class OpenRouterLLM(LLMProtocol):
    """OpenRouter API backend."""

    API_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, api_key: str = "", model: str = "minimax/minimax-m2.5", timeout: int = 45):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout

    def _headers(self) -> dict:
        h = {
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/cybermind-threat-intel",
            "X-Title": "CyberMind",
        }
        if self._api_key:
            h["Authorization"] = f"Bearer {self._api_key}"
        return h

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        try:
            resp = requests.post(
                self.API_URL,
                json={
                    "model": self._model,
                    "messages": [{"role": m.role, "content": m.content} for m in messages],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                headers=self._headers(),
                timeout=self._timeout,
            )
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                tokens = data.get("usage", {}).get("total_tokens", 0)
                return LLMResponse(text=content, provider="openrouter", model=self._model, tokens_used=tokens)
            return LLMResponse(text="", provider="openrouter", model=self._model)
        except Exception as e:
            print(f"[OpenRouter] error: {e}")
            return LLMResponse(text="", provider="openrouter", model=self._model)

    def stream(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        # OpenRouter supports streaming via SSE
        try:
            resp = requests.post(
                self.API_URL,
                json={
                    "model": self._model,
                    "messages": [{"role": m.role, "content": m.content} for m in messages],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                },
                headers=self._headers(),
                timeout=self._timeout,
                stream=True,
            )
            if resp.status_code == 200:
                import json

                for line in resp.iter_lines():
                    if line:
                        line_str = line.decode("utf-8", errors="replace")
                        if line_str.startswith("data: "):
                            data_str = line_str[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                if "content" in delta:
                                    yield delta["content"]
                            except json.JSONDecodeError:
                                continue
            else:
                # Fallback to non-streaming
                result = self.generate(messages, temperature, max_tokens)
                if result.text:
                    yield result.text
        except Exception as e:
            print(f"[OpenRouter] stream error: {e}")

    @property
    def provider_name(self) -> str:
        return "OpenRouter"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return True  # Free tier always available
