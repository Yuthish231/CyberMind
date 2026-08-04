"""
HuggingFace Transformers LLM Backend
Local, CPU-mode fallback.
"""

from __future__ import annotations

from typing import Any, Generator, List, cast

from backend.llm.base import LLMProtocol, LLMResponse, Message


class HuggingFaceLLM(LLMProtocol):
    """Hugging Face transformers pipeline backend (local CPU)."""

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
            print(f"[HuggingFace] Failed to load {self._model_name}: {e}")

    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self._pipeline:
            return LLMResponse(text="", provider="huggingface", model=self._model_name)
        try:
            prompt = self._messages_to_prompt(messages)
            result = self._pipeline(
                prompt[:4096],  # limit input length for small models
                max_length=min(max_tokens, 1500),
                do_sample=temperature > 0,
                temperature=max(temperature, 0.01),
            )
            text = result[0]["generated_text"] if result else ""
            return LLMResponse(text=text, provider="huggingface", model=self._model_name)
        except Exception as e:
            print(f"[HuggingFace] error: {e}")
            return LLMResponse(text="", provider="huggingface", model=self._model_name)

    def stream(
        self,
        messages: List[Message],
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

    @staticmethod
    def _messages_to_prompt(messages: List[Message]) -> str:
        parts = []
        for msg in messages:
            parts.append(msg.content)
        return "\n\n".join(parts)
