"""Orderbook normalization utilities shared across exchange plugins."""

from __future__ import annotations

import time
from typing import Any, Dict, Iterable, List, Tuple


def normalize_orderbook(snapshot: Dict[str, Any] | Any, pair: str | None = None) -> Dict[str, Any]:
    """Normalize a vendor orderbook payload into list-based bids/asks.

    Output format:
    {
      "pair": "BASE/QUOTE",
      "timestamp": <epoch-seconds>,
      "bids": [{"price": float, "quantity": float}, ...],  # sorted desc by price
      "asks": [{"price": float, "quantity": float}, ...],  # sorted asc by price
      ...<original keys preserved>
    }
    """
    base = dict(snapshot) if isinstance(snapshot, dict) else {}
    base["pair"] = pair or base.get("pair")
    base["timestamp"] = _normalize_timestamp(base.get("timestamp"))
    base["bids"] = _normalize_levels(base.get("bids"), descending=True)
    base["asks"] = _normalize_levels(base.get("asks"), descending=False)
    return base


def best_prices(snapshot: Dict[str, Any]) -> Tuple[float | None, float | None]:
    """Return best bid/ask prices from an already normalized snapshot."""
    bids = snapshot.get("bids") or []
    asks = snapshot.get("asks") or []
    best_bid = _to_float(bids[0].get("price")) if bids else None
    best_ask = _to_float(asks[0].get("price")) if asks else None
    return best_bid, best_ask


def _normalize_levels(raw: Any, *, descending: bool) -> List[Dict[str, float]]:
    levels: List[Dict[str, float]] = []
    if isinstance(raw, dict):
        source: Iterable[Any] = raw.items()
    elif isinstance(raw, (list, tuple)):
        source = raw
    else:
        source = ()
    for entry in source:
        price, quantity = _extract_price_quantity(entry)
        if price is None or quantity is None:
            continue
        levels.append({"price": price, "quantity": quantity})
    levels.sort(key=lambda item: item["price"], reverse=descending)
    return levels


def _extract_price_quantity(entry: Any) -> Tuple[float | None, float | None]:
    if isinstance(entry, dict):
        price = _to_float(
            entry.get("price")
            or entry.get("rate")
            or entry.get("px")
        )
        quantity = _to_float(
            entry.get("quantity")
            or entry.get("qty")
            or entry.get("amount")
            or entry.get("size")
            or entry.get("volume")
        )
        return price, quantity
    if isinstance(entry, tuple) and len(entry) == 2:
        return _to_float(entry[0]), _to_float(entry[1])
    if isinstance(entry, list) and len(entry) >= 2:
        return _to_float(entry[0]), _to_float(entry[1])
    return None, None


def _normalize_timestamp(value: Any) -> float:
    parsed = _to_float(value)
    if parsed is not None:
        # Milliseconds from some exchanges.
        if parsed > 10_000_000_000:
            return parsed / 1000.0
        return parsed
    return time.time()


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
