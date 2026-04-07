from backend.algorithms.registry import get_algorithms


def build_sample_context():
    snapshot = {
        "pair": "BTC/USDT",
        "bids": [
            {"price": 120.0, "quantity": 10},
            {"price": 119.5, "quantity": 5},
        ],
        "asks": [
            {"price": 125.0, "quantity": 1},
            {"price": 125.5, "quantity": 0.5},
        ],
    }
    trades = [
        {"price": 100, "quantity": 0.1, "side": "buy", "timestamp": 1},
        {"price": 101, "quantity": 0.12, "side": "sell", "timestamp": 2},
        {"price": 99, "quantity": 0.08, "side": "buy", "timestamp": 3},
        {"price": 100, "quantity": 5.0, "side": "buy", "timestamp": 4},
    ]
    return {"snapshot": snapshot, "trades": trades}


def build_multi_exchange_context():
    return {
        "snapshot": {
            "bids": [{"price": 100, "quantity": 1}],
            "asks": [{"price": 101, "quantity": 1}],
        },
        "trades": [{"price": 100, "quantity": 0.1, "side": "buy"}] * 15,
        "exchanges": {
            "exchange1": {
                "snapshot": {
                    "bids": [{"price": 100.0, "quantity": 10}],
                    "asks": [{"price": 101.0, "quantity": 10}],
                }
            },
            "exchange2": {
                "snapshot": {
                    "bids": [{"price": 102.0, "quantity": 10}],
                    "asks": [{"price": 103.0, "quantity": 10}],
                }
            },
        },
    }


def test_algorithms_generate_insights():
    context = build_sample_context()
    results = {}
    for algorithm in get_algorithms():
        result = algorithm.analyze(context)
        results[algorithm.name] = result
    assert "market_maker" in results
    assert "momentum" in results
    assert "order_book_imbalance" in results
    assert "mean_reversion" in results
    assert "grid_trading" in results
    assert "volume_spike" in results
    for name, payload in results.items():
        assert payload is not None
        assert isinstance(payload, dict)
    assert results["order_book_imbalance"]
    assert "signal" in results["mean_reversion"]


def test_arbitrage_algorithm_detects_opportunity():
    from backend.algorithms.strategies import ArbitrageAlgorithm

    algo = ArbitrageAlgorithm()
    context = build_multi_exchange_context()
    result = algo.analyze(context)
    assert result
    assert "profit_pct" in result


def test_breakout_algorithm_detects_resistance_break():
    from backend.algorithms.strategies import BreakoutAlgorithm

    algo = BreakoutAlgorithm()
    # First 20 prices at 100, then 2 at 130 to break resistance
    trades = [{"price": 100, "quantity": 0.1, "side": "buy"} for _ in range(20)]
    trades.append({"price": 130, "quantity": 0.1, "side": "buy"})
    context = {"trades": trades, "snapshot": {}}
    result = algo.analyze(context)
    assert result.get("action") == "buy"
    assert result.get("breakout") == "resistance"


def test_breakout_algorithm_detects_support_break():
    from backend.algorithms.strategies import BreakoutAlgorithm

    algo = BreakoutAlgorithm()
    trades = [{"price": 100, "quantity": 0.1, "side": "sell"} for _ in range(20)]
    trades.append({"price": 70, "quantity": 0.1, "side": "sell"})
    context = {"trades": trades, "snapshot": {}}
    result = algo.analyze(context)
    assert result.get("action") == "sell"
    assert result.get("breakout") == "support"


def test_adaptive_rl_detects_regime():
    from backend.algorithms.strategies import AdaptiveRLAlgorithm

    algo = AdaptiveRLAlgorithm()
    trades = [
        {"price": p, "quantity": 0.1, "side": "buy"} for p in [100, 101, 102, 103, 104]
    ]
    context = {"trades": trades, "snapshot": {}}
    result = algo.analyze(context)
    assert result
    assert "regime" in result
    assert "signal" in result
