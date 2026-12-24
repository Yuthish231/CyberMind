"""
LLM Protocol
Abstract interface for pluggable LLM backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Generator
from dataclasses import dataclass, field


@dataclass
class Message:
    """Chat message."""

    role: str  # "system", "user", "assistant"
    content: str


@dataclass
class LLMResponse:
    """Structured LLM response."""

    text: str
    provider: str
    model: str
    tokens_used: int = 0
    metadata: dict = field(default_factory=dict)


class LLMProtocol(ABC):
    """Interface every LLM backend must implement.

    Backends never raise on a failed call: they return/yield nothing and put a
    short human-readable reason in ``last_error`` so callers can fall back to an
    extractive answer and tell the user why.
    """

    last_error: str = ""
    # Rough cap on document text sent in one summary prompt.
    max_input_chars: int = 60_000

    @abstractmethod
    def generate(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Synchronous generation."""
        ...

    @abstractmethod
    def stream(
        self,
        messages: list[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> Generator[str, None, None]:
        """Streaming generation — yields tokens."""
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider name."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the backend is available and responding."""
        ...


def short_error(exc: object, limit: int = 200) -> str:
    """Collapse an exception/response body into one short line."""
    text = " ".join(str(exc).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
