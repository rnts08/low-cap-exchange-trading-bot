"""Sample strategy implementations derived from ALGORITHMS.md."""

from typing import Dict, Any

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


@register_algorithm
class OrderBookImbalanceAlgorithm(Algorithm):
    name = "order_book_imbalance"
    description = "Signals when top-level depth favors one side of the book."
    parameters = {
        "depth_levels": 3,
        "imbalance_threshold": 0.1,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = context.get("snapshot", {})
        bids = snapshot.get("bids") or []
        asks = snapshot.get("asks") or []
        depth = min(self.parameters["depth_levels"], len(bids), len(asks))
        if depth == 0:
            return {}
        bid_volume = sum(float(level.get("quantity", 0)) for level in bids[:depth])
        ask_volume = sum(float(level.get("quantity", 0)) for level in asks[:depth])
        total = bid_volume + ask_volume
        if total == 0:
            return {}
        imbalance = (bid_volume - ask_volume) / total
        if abs(imbalance) < self.parameters["imbalance_threshold"]:
            return {}
        side = "buy" if imbalance > 0 else "sell"
        return {"imbalance": imbalance, "preferred_side": side, "depth": depth}


@register_algorithm
class MeanReversionAlgorithm(Algorithm):
    name = "mean_reversion"
    description = "Looks for mid-price deviations from recent trade averages."
    parameters = {
        "lookback_trades": 5,
        "deviation_threshold": 0.01,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = context.get("snapshot", {})
        trades = list(context.get("trades") or [])
        if not trades:
            return {}
        window = max(2, min(len(trades), self.parameters["lookback_trades"]))
        prices = []
        for trade in trades[-window:]:
            price = trade.get("price") or trade.get("trade_price") or trade.get("rate")
            if price is None:
                continue
            prices.append(float(price))
        if len(prices) < 2:
            return {}
        mid = self._mid_price(snapshot)
        if mid is None:
            return {}
        average = sum(prices) / len(prices)
        deviation = (mid - average) / max(average, 1e-6)
        if abs(deviation) < self.parameters["deviation_threshold"]:
            return {}
        signal = "buy" if deviation < 0 else "sell"
        return {
            "mid": mid,
            "mean": average,
            "deviation_pct": deviation,
            "signal": signal,
        }

    @staticmethod
    def _mid_price(snapshot: Dict[str, Any]) -> float | None:
        bids = snapshot.get("bids") or []
        asks = snapshot.get("asks") or []
        if not bids or not asks:
            return None
        return (float(bids[0].get("price", 0)) + float(asks[0].get("price", 0))) / 2


@register_algorithm
class GridTradingAlgorithm(Algorithm):
    name = "grid_trading"
    description = "Estimates distance to synthetic grid levels to keep book balance."
    parameters = {
        "grid_spacing": 0.02,
        "grid_levels": 7,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = context.get("snapshot", {})
        mid = self._mid_price(snapshot)
        if mid is None:
            return {}
        spacing_pct = self.parameters["grid_spacing"]
        spacing = mid * spacing_pct
        if spacing <= 0:
            return {}
        level = round(mid / spacing)
        target_price = level * spacing
        deviation = (mid - target_price) / spacing
        direction = "buy" if deviation < 0 else "sell"
        return {
            "grid_level": level,
            "deviation": deviation,
            "suggested_side": direction,
            "level_spacing": spacing_pct,
        }

    @staticmethod
    def _mid_price(snapshot: Dict[str, Any]) -> float | None:
        bids = snapshot.get("bids") or []
        asks = snapshot.get("asks") or []
        if not bids or not asks:
            return None
        return (float(bids[0].get("price", 0)) + float(asks[0].get("price", 0))) / 2


@register_algorithm
class VolumeSpikeAlgorithm(Algorithm):
    name = "volume_spike"
    description = "Flags outsized trades relative to a rolling volume baseline."
    parameters = {
        "volume_window": 4,
        "spike_multiplier": 2.0,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        trades = list(context.get("trades") or [])
        if len(trades) < 2:
            return {}
        window = min(len(trades), self.parameters["volume_window"])
        volumes = []
        for trade in trades[-window:]:
            qty = (
                trade.get("quantity")
                or trade.get("qty")
                or trade.get("amount")
                or trade.get("size")
            )
            if qty is None:
                continue
            volumes.append(abs(float(qty)))
        if not volumes:
            return {}
        avg_volume = sum(volumes) / len(volumes)
        latest = volumes[-1]
        spike = latest / max(avg_volume, 1e-6)
        if spike < self.parameters["spike_multiplier"]:
            return {}
        side = (trades[-1].get("side") or "").lower()
        signal = "sell" if side.startswith("sell") else "buy"
        return {"spike_ratio": spike, "volume": latest, "signal": signal}
