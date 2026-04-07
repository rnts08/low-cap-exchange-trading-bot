from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Iterable, Any


@dataclass
class ExchangeStatus:
    last_success: float = 0.0
    failures: int = 0
    latency: float = 0.0


class ExchangeClient(ABC):
    """Base interface for all exchange clients."""

    def __init__(self):
        self.status = ExchangeStatus()

    @abstractmethod
    def fetch_orderbook(self, pair: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def fetch_balances(self) -> Dict[str, Dict[str, float]]:
        raise NotImplementedError

    @abstractmethod
    def fetch_orderbook(self, pair: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def fetch_tickers(self) -> Iterable[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def execute_order(
        self, pair: str, side: str, price: float, quantity: float
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def place_limit_order(
        self, pair: str, side: str, price: float, quantity: float
    ) -> Dict[str, Any]:
        """Optional: alias for execute_order."""
        return self.execute_order(pair, side, price, quantity)

    def cancel_order(self, order_id: int) -> Dict[str, Any]:
        raise NotImplementedError

    def record_success(self, latency: float) -> None:
        self.status.last_success = latency
        self.status.latency = latency

    def record_failure(self) -> None:
        self.status.failures += 1
