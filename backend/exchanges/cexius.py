"""Cexius exchange implementation."""

import time
from typing import Dict, Iterable, Any

import requests

from backend.api_client import register_exchange
from backend.exchanges.base import ExchangeClient
from backend.orderbook import normalize_orderbook
from backend.pair_utils import normalize_pair


class CexiusClient(ExchangeClient):
    BASE_URL = "https://cexius.com/api/v2"

    def __init__(self, api_key: str, api_secret: str | None = None):
        super().__init__()
        self.api_key = api_key
        self.api_secret = api_secret
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "nestex-market-maker/1.0",
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
            }
        )

    def _public_get(
        self, path: str, params: Dict[str, Any] | None = None
    ) -> Dict[str, Any]:
        start = time.time()
        resp = self.session.get(f"{self.BASE_URL}{path}", params=params, timeout=10)
        resp.raise_for_status()
        self.record_success(time.time() - start)
        return resp.json()

    def _private_post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return (
            self._public_get(path, params=payload)
            if not payload
            else self.session.post(
                f"{self.BASE_URL}{path}", json=payload, timeout=10
            ).json()
        )

    def fetch_orderbook(self, pair: str) -> Dict[str, Any]:
        market = pair.replace("/", "-")
        payload = self._public_get(f"/markets/{market}/orderbook")
        payload.setdefault("pair", pair)
        payload.setdefault("timestamp", time.time())
        return normalize_orderbook(payload, pair=pair)

    def fetch_balances(self) -> Dict[str, Dict[str, float]]:
        resp = self._public_get("/balances")
        balances = resp.get("balances", {})
        result = {}
        for asset, data in balances.items():
            if isinstance(data, dict):
                available = data.get("available") or data.get("balance") or 0
                locked = data.get("locked") or data.get("hold") or 0
            else:
                available = data
                locked = 0
            try:
                result[asset.upper()] = {
                    "available": float(available),
                    "locked": float(locked),
                }
            except (TypeError, ValueError):
                continue
        return result

    def fetch_tickers(self) -> Iterable[Dict[str, Any]]:
        resp = self._public_get("/markets/tickers")
        tickers = resp.get("data") or resp.get("tickers") or []
        normalized_tickers: list[Dict[str, Any]] = []
        for ticker in tickers:
            pair = normalize_pair(ticker.get("market") or ticker.get("symbol"))
            if not pair:
                continue
            normalized_tickers.append({**ticker, "pair": pair})
        return normalized_tickers

    def fetch_trades(self) -> Iterable[Dict[str, Any]]:
        resp = self._public_get("/trading/trades")
        return resp.get("data") or []

    def fetch_orders(self) -> Iterable[Dict[str, Any]]:
        resp = self._public_get("/trading/orders")
        return resp.get("data") or []

    def execute_order(
        self, pair: str, side: str, price: float, quantity: float
    ) -> Dict[str, Any]:
        market = pair.replace("/", "-")
        payload = {
            "market": market,
            "side": side.lower(),
            "price": f"{price:.8f}",
            "size": f"{quantity:.8f}",
        }
        resp = self.session.post(
            f"{self.BASE_URL}/trading/order", json=payload, timeout=10
        )
        resp.raise_for_status()
        return resp.json()

    def cancel_order(self, order_id: int) -> Dict[str, Any]:
        resp = self.session.delete(
            f"{self.BASE_URL}/trading/orders/{order_id}", timeout=10
        )
        resp.raise_for_status()
        return resp.json()


register_exchange(
    "cexius",
    lambda credentials: CexiusClient(api_key=credentials.get("api_key", "")),
    display_name="Cexius",
)
