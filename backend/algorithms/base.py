"""Base interfaces for pluggable trading algorithms."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Any


class Algorithm(ABC):
    name: str = "base"
    description: str = "Abstract strategy interface."
    parameters: Dict[str, Any] = {}

    @abstractmethod
    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Return metrics or signals derived from market context."""
        ...
