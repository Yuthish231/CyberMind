"""
HuggingFace Transformers LLM Backend
Local, CPU-mode fallback.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from typing import Any

from backend.llm.base import LLMProtocol, LLMResponse, Message, short_error

logger = logging.getLogger(__name__)


class HuggingFaceLLM(LLMProtocol):
    """Hugging Face transformers pipeline backend (local CPU)."""

    # FLAN-T5 reads about 512 tokens; dense CTI text runs ~3 characters per token.
    PROMPT_CHARS = 1800
    max_input_chars = 1500

    def __init__(self, model_name: str = "google/flan-t5-base"):
        self._model_name = model_name
        self._pipeline = None
        self._init_pipeline()

    def _init_pipeline(self) -> None:
        try:
            from transformers import pipeline

            pipeline_func: Any = pipeline
            self._pipeline = pipeline_func(
                "text2text-generation",
                model=self._model_name,
                device="cpu",
            )
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("HuggingFace: failed to load %s: %s", self._model_name, self.last_error)

    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        empty = LLMResponse(text="", provider="huggingface", model=self._model_name)
        if not self._pipeline:
            return empty
        self.last_error = ""
        try:
            result = self._pipeline(
                self._messages_to_prompt(messages),
                max_new_tokens=min(max_tokens, 256),
                do_sample=False,
                truncation=True,
            )
            text = result[0]["generated_text"] if result else ""
            return LLMResponse(text=text, provider="huggingface", model=self._model_name)
        except Exception as e:
            self.last_error = short_error(e)
            logger.error("HuggingFace error: %s", self.last_error)
            return empty

    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        # HF pipelines don't natively stream — yield full result
        result = self.generate(messages, temperature, max_tokens)
        if result.text:
            yield result.text

    @property
    def provider_name(self) -> str:
        return "HuggingFace"

    @property
    def model_name(self) -> str:
        return self._model_name

    def is_available(self) -> bool:
        return self._pipeline is not None

    @classmethod
    def _messages_to_prompt(cls, messages: list[Message]) -> str:
        """Fit the last user message in the window, keeping its start and its end.

        The question comes after the retrieved context, so cutting only the tail
        would drop the question itself.
        """
        prompt = messages[-1].content if messages else ""
        if len(prompt) <= cls.PROMPT_CHARS:
            return prompt
        tail = 300
        return f"{prompt[: cls.PROMPT_CHARS - tail]}\n…\n{prompt[-tail:]}"
