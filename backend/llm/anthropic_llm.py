"""
Anthropic LLM Backend
"""

from __future__ import annotations

import logging
from collections.abc import Generator

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class AnthropicLLM(LLMProtocol):
    """Anthropic Claude API backend.

    ``temperature`` is accepted for interface compatibility but not sent: current
    Claude models reject sampling parameters with a 400 error.
    """

    def __init__(self, api_key: str, model: str = "claude-sonnet-5-6", timeout: int = 60):
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        if not self._api_key:
            self.last_error = "CYBERMIND_ANTHROPIC_API_KEY is not set"
            return
        try:
            from anthropic import Anthropic

            self._client = Anthropic(api_key=self._api_key, timeout=self._timeout)
        except ImportError:
            self.last_error = "anthropic is not installed (pip install anthropic)"
            logger.error("Anthropic: %s", self.last_error)

    def _request(self, messages: list[Message], max_tokens: int) -> dict:
        request = {
            "model": self._model,
            "messages": [
                {"role": m.role, "content": m.content} for m in messages if m.role != "system"
            ],
            "max_tokens": max_tokens,
        }
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        if system:
            request["system"] = system
        return request

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        empty = LLMResponse(text="", provider="anthropic", model=self._model)
        if not self._client:
            return empty
        self.last_error = ""
        try:
            resp = self._client.messages.create(**self._request(messages, max_tokens))
            # The first block can be a thinking block, so pick the text ones.
            text = "".join(b.text for b in resp.content if b.type == "text")
            return LLMResponse(
                text=text,
                provider="anthropic",
                model=self._model,
                tokens_used=(
                    (resp.usage.input_tokens + resp.usage.output_tokens) if resp.usage else 0
                ),
            )
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Anthropic error: %s", self.last_error)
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
            with self._client.messages.stream(**self._request(messages, max_tokens)) as stream:
                yield from stream.text_stream
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("Anthropic stream error: %s", self.last_error)

    @property
    def provider_name(self) -> str:
        return "Anthropic"

    @property
    def model_name(self) -> str:
        return self._model

    def is_available(self) -> bool:
        return self._client is not None
