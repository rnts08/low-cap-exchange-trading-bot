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
            "volumes": {
                "bid": float(bids[0].get("quantity", 0)),
                "ask": float(asks[0].get("quantity", 0)),
            },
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
        prices = [
            float(t.get("price") or t.get("trade_price") or 0) for t in trades[-3:]
        ]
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


@register_algorithm
class ArbitrageAlgorithm(Algorithm):
    name = "arbitrage"
    description = "Detects cross-exchange price differences for potential arbitrage."
    parameters = {
        "min_price_diff": 0.005,
        "min_volume": 0.001,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        exchanges = context.get("exchanges", {})
        if len(exchanges) < 2:
            return {}
        prices = {}
        for exchange, data in exchanges.items():
            snapshot = data.get("snapshot", {})
            bids = snapshot.get("bids") or []
            asks = snapshot.get("asks") or []
            if not bids or not asks:
                continue
            prices[exchange] = {
                "bid": float(bids[0].get("price", 0)),
                "ask": float(asks[0].get("price", 0)),
                "bid_qty": float(bids[0].get("quantity", 0)),
                "ask_qty": float(asks[0].get("quantity", 0)),
            }
        if len(prices) < 2:
            return {}
        opportunities = []
        exchange_names = list(prices.keys())
        for i, ex1 in enumerate(exchange_names):
            for ex2 in exchange_names[i + 1 :]:
                p1, p2 = prices[ex1], prices[ex2]
                buy_ex = ex1 if p1["ask"] < p2["bid"] else ex2
                sell_ex = ex2 if p1["ask"] < p2["bid"] else ex1
                buy_price = min(p1["ask"], p2["ask"])
                sell_price = max(p1["bid"], p2["bid"])
                diff_pct = (sell_price - buy_price) / max(buy_price, 1e-6)
                if diff_pct >= self.parameters["min_price_diff"]:
                    opportunities.append(
                        {
                            "buy_exchange": buy_ex,
                            "sell_exchange": sell_ex,
                            "profit_pct": diff_pct,
                            "buy_price": buy_price,
                            "sell_price": sell_price,
                        }
                    )
        if not opportunities:
            return {}
        best = max(opportunities, key=lambda x: x["profit_pct"])
        return {
            "action": "buy"
            if best["buy_exchange"] != context.get("current_exchange")
            else "sell",
            "profit_pct": best["profit_pct"],
            "buy_exchange": best["buy_exchange"],
            "sell_exchange": best["sell_exchange"],
        }


@register_algorithm
class BreakoutAlgorithm(Algorithm):
    name = "breakout"
    description = "Enters positions when price breaks key support/resistance levels."
    parameters = {
        "range_window": 10,
        "breakout_threshold": 0.02,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        trades = list(context.get("trades") or [])
        if len(trades) < self.parameters["range_window"]:
            return {}
        prices = []
        for trade in trades:
            price = trade.get("price") or trade.get("trade_price") or trade.get("rate")
            if price is None:
                continue
            prices.append(float(price))
        if len(prices) < self.parameters["range_window"]:
            return {}
        window = self.parameters["range_window"]
        range_prices = prices[:-1][-window:] if len(prices) > 1 else prices[-window:]
        current_price = prices[-1]
        support = min(range_prices)
        resistance = max(range_prices)
        threshold = self.parameters["breakout_threshold"]
        if current_price >= resistance * (1 + threshold):
            return {
                "action": "buy",
                "breakout": "resistance",
                "price": current_price,
                "resistance": resistance,
            }
        if current_price <= support * (1 - threshold):
            return {
                "action": "sell",
                "breakout": "support",
                "price": current_price,
                "support": support,
            }
        return {}
        prices = []
        for trade in trades:
            price = trade.get("price") or trade.get("trade_price") or trade.get("rate")
            if price is None:
                continue
            prices.append(float(price))
        if len(prices) < self.parameters["range_window"]:
            return {}
        window = self.parameters["range_window"]
        recent_prices = prices[-window:]
        current_price = prices[-1]
        support = min(recent_prices)
        resistance = max(recent_prices)
        threshold = self.parameters["breakout_threshold"]
        if current_price >= resistance * (1 + threshold):
            return {
                "action": "buy",
                "breakout": "resistance",
                "price": current_price,
                "resistance": resistance,
            }
        if current_price <= support * (1 - threshold):
            return {
                "action": "sell",
                "breakout": "support",
                "price": current_price,
                "support": support,
            }
        return {}


@register_algorithm
class AdaptiveRLAlgorithm(Algorithm):
    name = "adaptive_rl"
    description = "Simple adaptive strategy using regime detection."
    parameters = {
        "volatility_window": 5,
        "trend_threshold": 0.01,
        "memory_size": 20,
    }

    def analyze(self, context: Dict[str, Any]) -> Dict[str, Any]:
        trades = list(context.get("trades") or [])
        snapshot = context.get("snapshot", {})
        if len(trades) < self.parameters["volatility_window"]:
            return {}
        prices = []
        for trade in trades:
            price = trade.get("price") or trade.get("trade_price")
            if price is None:
                continue
            prices.append(float(price))
        if len(prices) < 3:
            return {}
        current_price = prices[-1]
        avg_price = sum(prices) / len(prices)
        volatility = self._compute_volatility(prices)
        trend = (current_price - prices[0]) / max(prices[0], 1e-6)
        regime = self._detect_regime(trend, volatility)
        signal = self._generate_signal(regime, trend)
        return {
            "regime": regime,
            "signal": signal,
            "volatility": volatility,
            "trend_pct": trend,
            "current_price": current_price,
            "avg_price": avg_price,
        }

    def _compute_volatility(self, prices):
        if len(prices) < 2:
            return 0.0
        window = min(len(prices), self.parameters["volatility_window"])
        recent = prices[-window:]
        mean = sum(recent) / len(recent)
        variance = sum((p - mean) ** 2 for p in recent) / len(recent)
        return (variance**0.5) / max(mean, 1e-6)

    def _detect_regime(self, trend, volatility):
        if volatility > 0.05:
            return "high_volatility"
        if volatility > 0.02:
            return "medium_volatility"
        if abs(trend) > self.parameters["trend_threshold"]:
            return "trending"
        return "range_bound"

    def _generate_signal(self, regime, trend):
        if regime == "high_volatility":
            return "hold"
        if regime == "range_bound":
            return "hold"
        if trend > self.parameters["trend_threshold"]:
            return "buy"
        if trend < -self.parameters["trend_threshold"]:
            return "sell"
        return "hold"
