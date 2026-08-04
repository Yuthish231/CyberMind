"""
LLM Protocol
Abstract interface for pluggable LLM backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Generator, List, Optional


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
    """Interface every LLM backend must implement."""

    @abstractmethod
    def generate(
        self,
        messages: List[Message],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Synchronous generation."""
        ...

    @abstractmethod
    def stream(
        self,
        messages: List[Message],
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
