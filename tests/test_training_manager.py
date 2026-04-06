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
