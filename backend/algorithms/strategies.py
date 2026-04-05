"""Sample strategy implementations derived from ALGORITHMS.md."""

from typing import Dict, Any, Iterable

from backend.algorithms.base import Algorithm
from backend.algorithms.registry import register_algorithm


@register_algorithm
class MarketMakingAlgorithm(Algorithm):
    name = "market_maker"
    description = "Monitors spread and depth to adapt quoting."
    parameters = {
        "spread_base": 0.005,
        "order_refresh_rate": 1.0,
        "latency_tolerance": 0.5,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = context.get("snapshot", {})
        bids = snapshot.get("bids") or []
        asks = snapshot.get("asks") or []
        if not bids or not asks:
            return {}
        bid = float(bids[0]["price"])
        ask = float(asks[0]["price"])
        mid = (bid + ask) / 2
        spread = (ask - bid) / max(mid, 1e-6)
        return {
            "spread": spread,
            "mid": mid,
            "volumes": {"bid": float(bids[0].get("quantity", 0)), "ask": float(asks[0].get("quantity", 0))},
        }


@register_algorithm
class MomentumAlgorithm(Algorithm):
    name = "momentum"
    description = "Tracks short-term momentum."
    parameters = {
        "lookback_period": 5,
        "threshold": 0.003,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = context.get("snapshot", {})
        trades = context.get("trades") or []
        if len(trades) < 2:
            return {}
        prices = [float(t.get("price") or t.get("trade_price") or 0) for t in trades[-3:]]
        if len(prices) < 2:
            return {}
        momentum = prices[-1] - prices[0]
        return {"momentum": momentum, "last_price": prices[-1]}
