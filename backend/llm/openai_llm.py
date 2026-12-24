"""
OpenAI LLM Backend
"""

from __future__ import annotations

import logging
from collections.abc import Generator

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class OpenAILLM(LLMProtocol):
    """OpenAI API backend."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        if not self._api_key:
            self.last_error = "CYBERMIND_OPENAI_API_KEY is not set"
            return
        try:
            from openai import OpenAI

            self._client = OpenAI(api_key=self._api_key, timeout=self._timeout)
        except ImportError:
            self.last_error = "openai is not installed (pip install openai)"
            logger.error("OpenAI: %s", self.last_error)

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        empty = LLMResponse(text="", provider="openai", model=self._model)
        if not self._client:
            return empty
        self.last_error = ""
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
            self.last_error = short_error(e)
            logger.error("OpenAI error: %s", self.last_error)
            return empty

    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        if not self._client:
            return
        self.last_error = ""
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
            self.last_error = short_error(e)
            logger.error("OpenAI stream error: %s", self.last_error)

    @property
    def provider_name(self) -> str:
        return "OpenAI"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None
