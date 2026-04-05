"""Nestex-specific exchange implementation using real public/private APIs."""

import threading
import time
from typing import Dict, Iterable, Any

import requests

from backend.exchanges.base import ExchangeClient


class NestexClient(ExchangeClient):
    PUBLIC_BASE = "https://trade.nestex.one/api/cg"
    PRIVATE_BASE = "https://trade.nestex.one/api/v2"
    RATE_LIMIT_SECONDS = 5.0

    def __init__(self, api_key: str, api_secret: str):
        super().__init__()
        self.api_key = api_key
        self.api_secret = api_secret
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "nestex-market-maker/1.0"})
        self._lock = threading.Lock()
        self._last_private_call = 0.0

    def _private_post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            wait = self.RATE_LIMIT_SECONDS - (now - self._last_private_call)
            if wait > 0:
                time.sleep(wait)
            start = time.time()
            body = {"apikey": self.api_key, "apisecret": self.api_secret, **payload}
            resp = self.session.post(f"{self.PRIVATE_BASE}/{endpoint}", json=body, timeout=15)
            self._last_private_call = time.time()
        resp.raise_for_status()
        self.record_success(self._last_private_call - start)
        return resp.json()

    def fetch_orderbook(self, pair: str) -> Dict[str, Any]:
        ticker_id = self._pair_to_ticker(pair)
        resp = self.session.get(
            f"{self.PUBLIC_BASE}/orderbook",
            params={"ticker_id": ticker_id, "depth": 50},
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
        payload.setdefault("pair", pair)
        payload.setdefault("timestamp", time.time())
        return payload

    def fetch_balances(self) -> Dict[str, float]:
        payload = self._private_post("balances", {})
        return payload.get("balances", {})

    def fetch_tickers(self) -> Iterable[Dict[str, Any]]:
        resp = self.session.get(f"{self.PUBLIC_BASE}/tickers", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        raw = data.get("ticker", []) or data.get("data", []) or []
        return [
            {
                **ticker,
                "pair": ticker.get("ticker_id", "").replace("_", "/"),
            }
            for ticker in raw
        ]

    def fetch_trades(self) -> Iterable[Dict[str, Any]]:
        payload = self._private_post("trades", {})
        return payload.get("trades", [])

    def fetch_orders(self) -> Iterable[Dict[str, Any]]:
        payload = self._private_post("orders", {})
        return payload.get("orders", [])

    def execute_order(self, pair: str, side: str, price: float, quantity: float) -> Dict[str, Any]:
        payload = {
            "cur": self._pair_to_ticker(pair),
            "side": side.upper(),
            "qty": f"{quantity:.8f}",
            "price": f"{price:.8f}",
        }
        order = self._private_post("placelimitorder", payload)
        return order

    def cancel_order(self, order_id: int) -> Dict[str, Any]:
        return self._private_post("cancelorder", {"order_id": str(order_id)})

    def _pair_to_ticker(self, pair: str) -> str:
        return pair.replace("/", "_").upper()
