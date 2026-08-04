"""
Ollama LLM Backend
Local, free, no API key required.
"""

from __future__ import annotations

import json
from typing import Generator, List

import requests

from backend.llm.base import LLMProtocol, LLMResponse, Message


class OllamaLLM(LLMProtocol):
    """Ollama local LLM backend."""

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "mistral", timeout: int = 60):
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        prompt = self._messages_to_prompt(messages)
        try:
            resp = requests.post(
                f"{self._base_url}/api/generate",
                json={
                    "model": self._model,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
                timeout=self._timeout,
            )
            if resp.status_code == 200:
                data = resp.json()
                return LLMResponse(
                    text=data.get("response", ""),
                    provider="ollama",
                    model=self._model,
                    tokens_used=data.get("eval_count", 0),
                )
            return LLMResponse(text="", provider="ollama", model=self._model)
        except Exception as e:
            print(f"[Ollama] generate error: {e}")
            return LLMResponse(text="", provider="ollama", model=self._model)

    def stream(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        prompt = self._messages_to_prompt(messages)
        try:
            resp = requests.post(
                f"{self._base_url}/api/generate",
                json={
                    "model": self._model,
                    "prompt": prompt,
                    "stream": True,
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
                timeout=self._timeout,
                stream=True,
            )
            if resp.status_code == 200:
                for line in resp.iter_lines():
                    if line:
                        try:
                            chunk = json.loads(line)
                            if "response" in chunk:
                                yield chunk["response"]
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            print(f"[Ollama] stream error: {e}")

    @property
    def provider_name(self) -> str:
        return "Ollama"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self._base_url}/api/tags", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False

    @staticmethod
    def _messages_to_prompt(messages: List[Message]) -> str:
        parts = []
        for msg in messages:
            if msg.role == "system":
                parts.append(f"{msg.content}\n")
            elif msg.role == "user":
                parts.append(f"User: {msg.content}")
            elif msg.role == "assistant":
                parts.append(f"Assistant: {msg.content}")
        return "\n\n".join(parts)
