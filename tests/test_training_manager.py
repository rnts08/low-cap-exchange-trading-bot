from backend.training_manager import TrainingManager


def test_training_snapshot_tracks_pair_summary():
    manager = TrainingManager()
    timestamp = 123456.0
    insight = {
        "exchange": "nestex",
        "pair": "BTC/USDT",
        "algorithm": "momentum",
        "result": {"momentum": 0.01, "score": 0.01},
        "timestamp": timestamp,
    }
    manager._record_insight(insight)
    manager._update_pair_summary("nestex", "BTC/USDT", "momentum", 0.5, timestamp, {"momentum": 0.01})
    manager._record_exchange_summary("nestex", ("BTC/USDT",), 3, timestamp)
    snapshot = manager.status_snapshot()
    assert snapshot["pair_summary"]["BTC/USDT"]["algorithm"] == "momentum"
    assert snapshot["pair_summary"]["BTC/USDT"]["score"] == 0.5
    assert snapshot["insight_history"][-1]["pair"] == "BTC/USDT"
    assert snapshot["exchange_summary"]["nestex"]["pairs_tracked"] == 1


def test_training_snapshot_tracks_ghost_alignment():
    manager = TrainingManager()
    ghost = {"predicted_price": 100, "actual_price": 105, "timestamp": 123}
    recommendations = [
        {"algorithm": "order_book_imbalance", "score": 2.0, "side": "buy"},
        {"algorithm": "grid_trading", "score": 1.5, "side": "sell"},
    ]
    latest_trade = {"side": "buy", "price": 104, "quantity": 1, "timestamp": 123}
    manager._record_ghost_trade_event("nestex", "BTC/USDT", ghost, recommendations, latest_trade)
    snapshot = manager.status_snapshot()
    assert snapshot["ghost_alignment"]["matches"] == 1
    assert snapshot["ghost_alignment"]["mismatches"] == 0
    assert snapshot["ghost_alignment"]["unknown"] == 0
    assert snapshot["ghost_trades"][-1]["pair"] == "BTC/USDT"
    assert snapshot["ghost_trades"][-1]["alignment"] == "match"


def test_latest_trade_for_pair_returns_last_matching_trade():
    manager = TrainingManager()
    trades = [
        {"pair": "ETH/USDT", "side": "sell", "price": 10},
        {"pair": "btc/usdt", "side": "buy", "price": 11, "qty": 2},
    ]
    match = manager._latest_trade_for_pair(trades, "BTC/USDT")
    assert match["side"] == "buy"
    assert match["price"] == 11
    assert match["quantity"] == 2
