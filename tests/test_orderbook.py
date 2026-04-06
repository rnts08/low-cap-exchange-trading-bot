from backend.orderbook import best_prices, normalize_orderbook


def test_normalize_orderbook_handles_price_maps():
    raw = {
        "pair": "BTC/USDT",
        "timestamp": 1775463060000,
        "bids": {"100.0": 2.5, "101.0": 1.2},
        "asks": {"102.0": 4.1, "103.0": 3.8},
    }
    normalized = normalize_orderbook(raw)
    assert normalized["timestamp"] == 1775463060.0
    assert normalized["bids"][0] == {"price": 101.0, "quantity": 1.2}
    assert normalized["asks"][0] == {"price": 102.0, "quantity": 4.1}
    bid, ask = best_prices(normalized)
    assert bid == 101.0
    assert ask == 102.0


def test_normalize_orderbook_handles_array_levels():
    raw = {
        "pair": "DOGE/USDT",
        "bids": [["0.1", "25"], ["0.11", "10"]],
        "asks": [[0.12, 30], [0.13, 5]],
    }
    normalized = normalize_orderbook(raw)
    assert normalized["bids"][0] == {"price": 0.11, "quantity": 10.0}
    assert normalized["asks"][0] == {"price": 0.12, "quantity": 30.0}
