"""Utility to orchestrate multiple exchange clients."""

from dataclasses import dataclass
from typing import Dict, Iterable, Tuple, List, Any

from backend.api_client import get_exchange_client
from backend.audit import log_action
from backend.config import AppConfig
from backend.pair_utils import normalize_pair
from backend.exchanges.base import ExchangeClient


@dataclass
class ExchangeContext:
    name: str
    client: ExchangeClient
    pairs: Tuple[str, ...]


def _ensure_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_pair(pair: str | None) -> str | None:
    if not pair:
        return None
    return normalize_pair(pair)


def _normalize_balance_dict(balances: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    normalized: Dict[str, Dict[str, float]] = {}
    for asset, value in (balances or {}).items():
        if not asset:
            continue
        if isinstance(value, dict):
            available = _ensure_float(value.get("available") or value.get("balance"))
            locked = _ensure_float(value.get("locked") or value.get("hold"))
            if available is None:
                continue
            normalized[asset.upper()] = {
                "available": available,
                "locked": locked if locked is not None else 0.0,
            }
        else:
            numeric = _ensure_float(value)
            if numeric is None:
                continue
            normalized[asset.upper()] = {
                "available": numeric,
                "locked": 0.0,
            }
    return normalized


def _normalize_trade(entry: Dict[str, Any], exchange: str) -> Dict[str, Any] | None:
    pair = (
        entry.get("pair")
        or entry.get("market")
        or entry.get("symbol")
        or entry.get("ticker")
    )
    normalized_pair = _normalize_pair(pair)
    if not normalized_pair:
        return None
    side = (
        entry.get("side") or entry.get("type") or entry.get("order_type") or ""
    ).lower()
    quantity = _ensure_float(
        entry.get("qty")
        or entry.get("quantity")
        or entry.get("amount")
        or entry.get("size")
        or entry.get("volume")
    )
    price = _ensure_float(
        entry.get("price")
        or entry.get("rate")
        or entry.get("trade_price")
        or entry.get("avg_price")
        or entry.get("price_usd")
    )
    timestamp = (
        entry.get("trade_at")
        or entry.get("timestamp")
        or entry.get("time")
        or entry.get("created_at")
        or entry.get("created")
    )
    if not side:
        side = "unknown"
    if quantity is None or price is None:
        return None
    return {
        "exchange": exchange,
        "pair": normalized_pair,
        "side": side,
        "price": price,
        "quantity": quantity,
        "timestamp": timestamp,
    }


class ExchangeManager:
    def __init__(self, config: AppConfig):
        self.config = config
        self._contexts_cache: Tuple[ExchangeContext, ...] | None = None

    def contexts(self) -> Iterable[ExchangeContext]:
        if self._contexts_cache is not None:
            return tuple(self._contexts_cache)
        resolved: List[ExchangeContext] = []
        for name in self.config.enabled_exchanges:
            raw_creds = self.config.exchange_credentials.get(name) or {}
            if not raw_creds or not any(value for value in raw_creds.values()):
                continue
            creds = dict(raw_creds)
            try:
                client = get_exchange_client(name, creds)
            except Exception as exc:  # pragma: no cover
                log_action(
                    "exchange_client_init_failure",
                    {"exchange": name, "error": str(exc)},
                )
                continue
            pairs = self._resolve_pairs(name, client)
            resolved.append(ExchangeContext(name=name, client=client, pairs=pairs))
        self._contexts_cache = tuple(resolved)
        return tuple(self._contexts_cache)

    def _resolve_pairs(self, exchange: str, client: ExchangeClient) -> Tuple[str, ...]:
        has_explicit_selection = exchange in self.config.enabled_pairs
        configured_pairs = self.config.enabled_pairs.get(exchange)
        if has_explicit_selection:
            return tuple(configured_pairs or ())
        # Default onboarding: follow balance-backed pairs first so new exchanges do not
        # auto-enable every market before the user makes explicit selections.
        try:
            fallback_pairs = _pairs_from_balances(client, ())
        except Exception as exc:  # pragma: no cover
            log_action(
                "balance_pair_enrichment_failure",
                {"exchange": exchange, "error": str(exc)},
            )
            fallback_pairs = []
        return tuple(fallback_pairs or ())

    def available_pairs(self) -> List[Dict[str, str]]:
        pairs: List[Dict[str, str]] = []
        seen = set()
        for ctx in self.contexts():
            try:
                tickers = ctx.client.fetch_tickers()
            except Exception:
                continue
            for ticker in tickers:
                raw_pair = (
                    ticker.get("pair")
                    or ticker.get("market")
                    or ticker.get("ticker_id")
                )
                normalized = _normalize_pair(raw_pair)
                if not normalized:
                    continue
                key = (ctx.name, normalized)
                if key in seen:
                    continue
                seen.add(key)
                pairs.append({"exchange": ctx.name, "pair": normalized})
        pairs.sort(key=lambda entry: (entry["exchange"], entry["pair"]))
        return pairs

    def balance_summary(self) -> Dict[str, Dict[str, Dict[str, float]]]:
        summary = {}
        for ctx in self.contexts():
            try:
                raw = ctx.client.fetch_balances()
            except Exception:
                continue
            summary[ctx.name] = _normalize_balance_dict(raw or {})
        return summary

    def recent_trades(self, limit_per_exchange: int = 10) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        for ctx in self.contexts():
            try:
                trades = ctx.client.fetch_trades() or []
            except Exception:
                continue
            for trade in trades[:limit_per_exchange]:
                normalized = _normalize_trade(trade, ctx.name)
                if normalized:
                    entries.append(normalized)
        return entries

    def fetch_orderbook(self, exchange: str, pair: str) -> Dict[str, Any] | None:
        for ctx in self.contexts():
            if ctx.name != exchange:
                continue
            try:
                return ctx.client.fetch_orderbook(pair)
            except Exception:
                return None
        return None

    def fetch_tradebook(
        self, exchange: str, pair: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        for ctx in self.contexts():
            if ctx.name != exchange:
                continue
            try:
                trades = ctx.client.fetch_trades() or []
            except Exception:
                continue
            for trade in trades[:limit]:
                normalized = _normalize_trade(trade, ctx.name)
                if normalized and normalized.get("pair") == pair:
                    entries.append(normalized)
        return entries


def _pairs_from_balances(
    client: ExchangeClient, existing: Tuple[str, ...]
) -> List[str]:
    additions: List[str] = []
    try:
        balances = client.fetch_balances()
    except Exception as exc:
        log_action("balance_fetch_failure", {"error": str(exc)})
        return additions
    positive_assets = [
        asset.upper()
        for asset, amount in (balances or {}).items()
        if asset and (_ensure_float(amount) or 0) > 0
    ]
    if not positive_assets:
        return additions
    try:
        tickers = client.fetch_tickers()
    except Exception as exc:
        log_action("ticker_fetch_failure", {"error": str(exc)})
        return additions
    mapping: Dict[str, List[str]] = {}
    for ticker in tickers:
        raw_pair = (
            ticker.get("pair")
            or ticker.get("market")
            or ticker.get("symbol")
            or ticker.get("ticker_id")
        )
        normalized = _normalize_pair(raw_pair)
        if not normalized:
            continue
        base = normalized.split("/", 1)[0]
        mapping.setdefault(base, []).append(normalized)
    selected = set(existing or [])
    seen = set()
    for asset in positive_assets:
        for candidate in mapping.get(asset, []):
            if candidate not in selected and candidate not in seen:
                seen.add(candidate)
                additions.append(candidate)
                break
    return additions
