"""
Anthropic LLM Backend
"""

from __future__ import annotations

from typing import Generator, List

from backend.llm.base import LLMProtocol, LLMResponse, Message


class AnthropicLLM(LLMProtocol):
    """Anthropic Claude API backend."""

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        try:
            from anthropic import Anthropic
            self._client = Anthropic(api_key=self._api_key, timeout=self._timeout)
        except ImportError:
            print("[Anthropic] anthropic package not installed. pip install anthropic")

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self._client:
            return LLMResponse(text="", provider="anthropic", model=self._model)
        try:
            system_msg = ""
            chat_msgs = []
            for m in messages:
                if m.role == "system":
                    system_msg = m.content
                else:
                    chat_msgs.append({"role": m.role, "content": m.content})

            resp = self._client.messages.create(
                model=self._model,
                system=system_msg,
                messages=chat_msgs,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = resp.content[0].text if resp.content else ""
            return LLMResponse(
                text=text,
                provider="anthropic",
                model=self._model,
                tokens_used=(resp.usage.input_tokens + resp.usage.output_tokens) if resp.usage else 0,
            )
        except Exception as e:
            print(f"[Anthropic] error: {e}")
            return LLMResponse(text="", provider="anthropic", model=self._model)

    def stream(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        if not self._client:
            return
        try:
            system_msg = ""
            chat_msgs = []
            for m in messages:
                if m.role == "system":
                    system_msg = m.content
                else:
                    chat_msgs.append({"role": m.role, "content": m.content})

            with self._client.messages.stream(
                model=self._model,
                system=system_msg,
                messages=chat_msgs,
                temperature=temperature,
                max_tokens=max_tokens,
            ) as stream:
                for text in stream.text_stream:
                    yield text
        except Exception as e:
            print(f"[Anthropic] stream error: {e}")

    @property
    def provider_name(self) -> str:
        return "Anthropic"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None and bool(self._api_key)
