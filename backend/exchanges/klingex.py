"""KlingEx exchange client implementation using the public REST API."""

import time
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import requests

from backend.api_client import register_exchange
from backend.audit import log_action
from backend.exchanges.base import ExchangeClient
from backend.orderbook import normalize_orderbook
from backend.pair_utils import normalize_pair


class KlingexClient(ExchangeClient):
    BASE_URL = "https://api.klingex.io"

    # Scale factors to convert API values to actual amounts
    # These values are specific to KlingEx and should be configured here
    BALANCE_SCALE = 0.0000001  # 1e-7: API returns balances multiplied by 1e7
    ORDERBOOK_PRICE_SCALE = 0.00000001  # 1e-8: API returns prices multiplied by 1e8
    ORDERBOOK_QTY_SCALE = 0.00000001  # 1e-8: API returns quantities multiplied by 1e8

    def __init__(self, api_key: str, timeout: float = 30.0):
        super().__init__()
        self._api_key = api_key
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": "nestex-market-maker/1.0",
                "Content-Type": "application/json",
            }
        )
        self._pair_to_market: Dict[str, int] = {}
        try:
            self._ensure_market_cache()
        except requests.RequestException as exc:  # pragma: no cover
            log_action(
                "exchange_init_failure",
                {"exchange": "klingex", "error": str(exc)},
            )

    def _auth_headers(self) -> Dict[str, str]:
        headers = {}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        authenticated: bool = False,
    ) -> Any:
        url = f"{self.BASE_URL}{path}"
        headers = {}
        if authenticated:
            headers.update(self._auth_headers())
        resp = self._session.request(
            method,
            url,
            params=params,
            json=data,
            headers=headers,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def _ensure_market_cache(self) -> None:
        markets = self._request("GET", "/api/markets")
        mapping: Dict[str, int] = {}
        for raw in markets or []:
            base = raw.get("base_asset_symbol")
            quote = raw.get("quote_asset_symbol")
            if not base or not quote:
                continue
            pair = normalize_pair(f"{base}/{quote}")
            if not pair:
                continue
            mapping[pair] = raw.get("id")
        if mapping:
            self._pair_to_market = mapping

    def _market_id_for_pair(self, pair: str) -> Optional[int]:
        normalized = normalize_pair(pair)
        if not normalized:
            return None
        if normalized not in self._pair_to_market:
            self._ensure_market_cache()
        return self._pair_to_market.get(normalized)

    def fetch_orderbook(self, pair: str) -> Dict[str, Any]:
        market_id = self._market_id_for_pair(pair)
        if not market_id:
            raise ValueError(f"Unknown KlingEx market for pair {pair}")
        data = self._request(
            "GET",
            "/api/orderbook",
            params={"marketId": market_id, "isCmc": "false"},
        )
        price_scale = self.ORDERBOOK_PRICE_SCALE
        qty_scale = self.ORDERBOOK_QTY_SCALE
        bids = [
            {
                "price": float(entry[0]) * price_scale,
                "quantity": float(entry[1]) * qty_scale,
            }
            for entry in data.get("bids", [])
        ]
        asks = [
            {
                "price": float(entry[0]) * price_scale,
                "quantity": float(entry[1]) * qty_scale,
            }
            for entry in data.get("asks", [])
        ]
        snapshot = {
            "pair": normalize_pair(pair),
            "timestamp": time.time(),
            "bids": bids,
            "asks": asks,
        }
        return normalize_orderbook(snapshot, pair=pair)

    def fetch_balances(self) -> Dict[str, Dict[str, float]]:
        payload = self._request("GET", "/api/user-balances", authenticated=True)
        balances = {}
        scale = self.BALANCE_SCALE
        for entry in payload or []:
            symbol = (entry.get("symbol") or entry.get("asset") or "").upper()
            if not symbol:
                continue
            available = entry.get("available") or entry.get("balance")
            locked = entry.get("locked") or entry.get("hold") or 0
            try:
                balances[symbol] = {
                    "available": float(available) * scale if available else 0.0,
                    "locked": float(locked) * scale if locked else 0.0,
                }
            except (TypeError, ValueError):
                continue
        return balances

    def fetch_tickers(self) -> Iterable[Dict[str, Any]]:
        data = self._request("GET", "/api/tickers")
        tickers: List[Dict[str, Any]] = []
        for entry in data or []:
            ticker_id = entry.get("ticker_id") or entry.get("tickerId")
            normalized = (
                normalize_pair(str(ticker_id).replace("_", "/")) if ticker_id else None
            )
            if not normalized:
                continue
            tickers.append({**entry, "pair": normalized})
        return tickers

    def fetch_trades(self) -> Iterable[Dict[str, Any]]:
        params = {"status": "filled", "limit": 30}
        data = self._request(
            "GET", "/api/user-orders", params=params, authenticated=True
        )
        orders = data.get("orders") if isinstance(data, dict) else data
        price_scale = self.ORDERBOOK_PRICE_SCALE
        qty_scale = self.ORDERBOOK_QTY_SCALE
        history: List[Dict[str, Any]] = []
        for order in orders or []:
            symbol = order.get("symbol") or order.get("market") or ""
            pair = normalize_pair(str(symbol).replace("-", "/"))
            if not pair:
                continue
            filled = (
                order.get("filled_amount")
                or order.get("filledAmount")
                or order.get("amount")
            )
            price = order.get("price")
            timestamp = self._parse_timestamp(
                order.get("created_at") or order.get("createdAt")
            )
            history.append(
                {
                    "pair": pair,
                    "side": order.get("side", "").lower(),
                    "price": float(price) * price_scale if price else None,
                    "quantity": float(filled) * qty_scale if filled else None,
                    "timestamp": timestamp,
                }
            )
        return history

    @staticmethod
    def _parse_timestamp(value: Any) -> Optional[float]:
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                return None
            return parsed.timestamp() * 1000
        return None

    def execute_order(
        self, pair: str, side: str, price: float, quantity: float
    ) -> Dict[str, Any]:
        market_id = self._market_id_for_pair(pair)
        symbol = pair.replace("/", "-")
        payload = {
            "symbol": symbol.upper(),
            "tradingPairId": market_id,
            "side": side.upper(),
            "quantity": f"{(quantity / self.ORDERBOOK_QTY_SCALE):.8f}",
            "price": f"{(price / self.ORDERBOOK_PRICE_SCALE):.8f}",
            "rawValues": False,
        }
        return self._request(
            "POST", "/api/submit-order", data=payload, authenticated=True
        )

    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        payload = {
            "orderId": order_id,
        }
        return self._request(
            "POST", "/api/cancel-order", data=payload, authenticated=True
        )


register_exchange(
    "klingex",
    lambda credentials: KlingexClient(
        api_key=credentials.get("api_key", ""),
    ),
    display_name="KlingEx",
)
