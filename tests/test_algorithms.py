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
    assert results["order_book_imbalance"]  # imbalance detected
    assert "signal" in results["mean_reversion"]
