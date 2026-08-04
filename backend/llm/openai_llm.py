"""
OpenAI LLM Backend
"""

from __future__ import annotations

from typing import Generator, List

from backend.llm.base import LLMProtocol, LLMResponse, Message


class OpenAILLM(LLMProtocol):
    """OpenAI API backend."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            from openai import OpenAI
            self._client = OpenAI(api_key=self._api_key, timeout=self._timeout)
        except ImportError:
            print("[OpenAI] openai package not installed. pip install openai")

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self._client:
            return LLMResponse(text="", provider="openai", model=self._model)
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return LLMResponse(
                text=resp.choices[0].message.content or "",
                provider="openai",
                model=self._model,
                tokens_used=resp.usage.total_tokens if resp.usage else 0,
            )
        except Exception as e:
            print(f"[OpenAI] error: {e}")
            return LLMResponse(text="", provider="openai", model=self._model)

    def stream(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        if not self._client:
            return
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            for chunk in resp:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            print(f"[OpenAI] stream error: {e}")

    @property
    def provider_name(self) -> str:
        return "OpenAI"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None and bool(self._api_key)
