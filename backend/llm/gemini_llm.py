"""
Google Gemini LLM Backend
"""

from __future__ import annotations

from typing import Generator, List

from backend.llm.base import LLMProtocol, LLMResponse, Message


class GeminiLLM(LLMProtocol):
    """Google Gemini API backend."""

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            from google import genai
            self._client = genai.Client(api_key=self._api_key)
        except ImportError:
            print("[Gemini] google-genai package not installed. pip install google-genai")

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self._client:
            return LLMResponse(text="", provider="gemini", model=self._model)
        try:
            from google.genai import types

            prompt = self._messages_to_prompt(messages)
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            return LLMResponse(
                text=response.text or "",
                provider="gemini",
                model=self._model,
            )
        except Exception as e:
            print(f"[Gemini] error: {e}")
            return LLMResponse(text="", provider="gemini", model=self._model)

    def stream(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        if not self._client:
            return
        try:
            from google.genai import types

            prompt = self._messages_to_prompt(messages)
            response = self._client.models.generate_content_stream(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            print(f"[Gemini] stream error: {e}")
            yield f"⚠️ **Gemini API Error**: {e}"

    @property
    def provider_name(self) -> str:
        return "Gemini"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None and bool(self._api_key)

    @staticmethod
    def _messages_to_prompt(messages: List[Message]) -> str:
        parts = []
        for msg in messages:
            if msg.role == "system":
                parts.append(f"[System Instructions]\n{msg.content}\n")
            elif msg.role == "user":
                parts.append(f"User: {msg.content}")
            elif msg.role == "assistant":
                parts.append(f"Assistant: {msg.content}")
        return "\n\n".join(parts)
