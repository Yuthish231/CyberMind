"""
Offline LLM Backend
Used when no real LLM is configured. Always returns nothing, so the RAG pipeline
and summarizer answer extractively from the retrieved text.
"""

from __future__ import annotations

from collections.abc import Generator

from backend.llm.base import LLMProtocol, LLMResponse, Message


class OfflineLLM(LLMProtocol):
    """Null backend: no model, extractive answers only."""

    last_error = "no LLM is configured (see .env.example)"

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        return LLMResponse(text="", provider="offline", model=self.model_name)

    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        yield from ()

    @property
    def provider_name(self) -> str:
        return "Offline"

    @property
    def model_name(self) -> str:
        return "extractive"

    def is_available(self) -> bool:
        return False
