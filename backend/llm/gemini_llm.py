"""
Google Gemini LLM Backend
"""

from __future__ import annotations

import logging
from collections.abc import Generator

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class GeminiLLM(LLMProtocol):
    """Google Gemini API backend."""

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        if not self._api_key:
            self.last_error = "CYBERMIND_GEMINI_API_KEY is not set"
            return
        try:
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=self._timeout * 1000),  # ms
            )
        except ImportError:
            self.last_error = "google-genai is not installed (pip install google-genai)"
            logger.error("Gemini: %s", self.last_error)

    def _request(self, messages: list[Message], temperature: float, max_tokens: int) -> dict:
        from google.genai import types

        system, contents = self._split_messages(messages)
        return {
            "model": self._model,
            "contents": contents,
            "config": types.GenerateContentConfig(
                system_instruction=system or None,
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        }

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        empty = LLMResponse(text="", provider="gemini", model=self._model)
        if not self._client:
            return empty
        self.last_error = ""
        try:
            response = self._client.models.generate_content(
                **self._request(messages, temperature, max_tokens)
            )
            return LLMResponse(text=response.text or "", provider="gemini", model=self._model)
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Gemini error: %s", self.last_error)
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
            for chunk in self._client.models.generate_content_stream(
                **self._request(messages, temperature, max_tokens)
            ):
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Gemini stream error: %s", self.last_error)

    @property
    def provider_name(self) -> str:
        return "Gemini"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None

    @staticmethod
    def _split_messages(messages: list[Message]) -> tuple[str, list[dict]]:
        """Split into (system instruction, Gemini contents)."""
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in messages
            if m.role != "system"
        ]
        return system, contents
