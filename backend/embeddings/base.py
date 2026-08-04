"""
Embedding Protocol and Factory
Abstraction layer for pluggable embedding backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

import numpy as np


class EmbeddingProtocol(ABC):
    """Interface every embedding backend must implement."""

    @abstractmethod
    def embed_documents(self, texts: List[str]) -> np.ndarray:
        """Embed a list of document texts. Returns shape (N, dim)."""
        ...

    @abstractmethod
    def embed_query(self, text: str) -> np.ndarray:
        """Embed a single query. Returns shape (1, dim)."""
        ...

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Embedding dimensionality."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Human-readable model name."""
        ...
