from backend.training import simulate_ghost_trades


def test_simulate_ghost_trades_supports_map_orderbooks(monkeypatch):
    metrics = []
    monkeypatch.setattr("backend.training.record_training_metric", lambda pair, metric, value: metrics.append((pair, metric, value)))
    monkeypatch.setattr("backend.training.log_action", lambda *args, **kwargs: None)
    snapshot = {
        "pair": "BTC/USDT",
        "timestamp": 1775463060000,
        "bids": {"100.0": 2.0, "101.0": 1.0},
        "asks": {"102.0": 3.0},
    }
    ghost = simulate_ghost_trades(snapshot)
    assert ghost["pair"] == "BTC/USDT"
    assert ghost["predicted_price"] == 101.0
    assert ghost["actual_price"] == 102.0
    assert metrics[0][0] == "BTC/USDT"
