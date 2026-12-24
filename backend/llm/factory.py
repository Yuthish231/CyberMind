"""
LLM Factory
Auto-detect available backends or create by explicit config.
"""

from __future__ import annotations

import logging

from backend.config.settings import Settings, get_settings
from backend.llm.base import LLMProtocol
from backend.llm.offline import OfflineLLM

logger = logging.getLogger(__name__)

AUTO_ORDER = ("ollama", "openrouter", "openai", "anthropic", "gemini", "huggingface")


def create_llm(
    provider: str | None = None,
    settings: Settings | None = None,
) -> LLMProtocol:
    """
    Factory: create an LLM backend.

    If provider is "auto" or None, tries in order:
      Ollama → OpenRouter → OpenAI → Anthropic → Gemini → HuggingFace
    and ends on the offline (extractive) backend when none is usable.
    """
    s = settings or get_settings()
    provider = provider or s.llm_provider

    if provider != "auto":
        return _create_specific(provider, s)

    for name in AUTO_ORDER:
        try:
            llm = _create_specific(name, s)
            if llm.is_available():
                logger.info("Using LLM %s (%s)", llm.provider_name, llm.model_name)
                return llm
        except Exception as e:
            logger.warning("LLM provider %s unavailable: %s", name, e)

    logger.warning("No LLM available; answering extractively from the documents")
    return OfflineLLM()


def _create_specific(provider: str, s: Settings) -> LLMProtocol:
    if provider == "ollama":
        from backend.llm.ollama import OllamaLLM

        return OllamaLLM(
            base_url=s.ollama_url,
            model=s.llm_model,
            timeout=s.llm_timeout,
        )
    elif provider == "openrouter":
        from backend.llm.openrouter import OpenRouterLLM

        return OpenRouterLLM(
            api_key=s.openrouter_api_key,
            model=s.openrouter_model,
            timeout=s.llm_timeout,
        )
    elif provider == "openai":
        from backend.llm.openai_llm import OpenAILLM

        return OpenAILLM(
            api_key=s.openai_api_key,
            model=s.openai_model,
            timeout=s.llm_timeout,
        )
    elif provider == "anthropic":
        from backend.llm.anthropic_llm import AnthropicLLM

        return AnthropicLLM(
            api_key=s.anthropic_api_key,
            model=s.anthropic_model,
            timeout=s.llm_timeout,
        )
    elif provider == "gemini":
        from backend.llm.gemini_llm import GeminiLLM

        return GeminiLLM(
            api_key=s.gemini_api_key,
            model=s.gemini_model,
            timeout=s.llm_timeout,
        )
    elif provider == "huggingface":
        from backend.llm.huggingface import HuggingFaceLLM

        return HuggingFaceLLM(model_name="google/flan-t5-base")
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")
