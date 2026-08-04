"""
LLM Factory
Auto-detect available backends or create by explicit config.
"""

from __future__ import annotations

from typing import Optional

from backend.config.settings import Settings, get_settings
from backend.llm.base import LLMProtocol


def create_llm(
    provider: Optional[str] = None,
    settings: Optional[Settings] = None,
) -> LLMProtocol:
    """
    Factory: create an LLM backend.

    If provider is "auto" or None, tries in order:
      Ollama → OpenRouter → OpenAI → Anthropic → Gemini → HuggingFace
    """
    s = settings or get_settings()
    provider = provider or s.llm_provider

    if provider != "auto":
        return _create_specific(provider, s)

    # Auto-detect: try each in priority order
    candidates = [
        ("ollama", lambda: _create_specific("ollama", s)),
        ("openrouter", lambda: _create_specific("openrouter", s)),
        ("openai", lambda: _create_specific("openai", s)),
        ("anthropic", lambda: _create_specific("anthropic", s)),
        ("gemini", lambda: _create_specific("gemini", s)),
        ("huggingface", lambda: _create_specific("huggingface", s)),
    ]

    for name, factory in candidates:
        try:
            llm = factory()
            if llm.is_available():
                print(f"[LLM Factory] ✅ Using {llm.provider_name} ({llm.model_name})")
                return llm
        except Exception as e:
            print(f"[LLM Factory] {name} unavailable: {e}")
            continue

    # Ultimate fallback: return OpenRouter (free tier, always works online)
    print("[LLM Factory] ⚠️ No LLM available, using OpenRouter free tier")
    from backend.llm.openrouter import OpenRouterLLM
    return OpenRouterLLM(api_key="", model=s.openrouter_model)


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
