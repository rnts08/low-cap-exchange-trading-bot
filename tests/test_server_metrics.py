import pytest
from backend.config import AppConfig


class DummyCursor:
    def execute(self, *args, **kwargs):
        pass

    def fetchall(self):
        return []

    def fetchone(self):
        return None


class DummyConn:
    def cursor(self):
        return DummyCursor()

    def close(self):
        pass


def test_response_payload_includes_performance_metrics(monkeypatch):
    class DummyTracker:
        def summary(self):
            return {"execution_loop": {"count": 5, "avg_ms": 12.5}}

    config = AppConfig()
    config.mode = "training"
    config.enabled_exchanges = ["nestex"]
    config.exchange_credentials = {}
    config.enabled_pairs = {}
    config.budget_per_pair = 100.0
    config.max_drawdown = 5.0
    config.retention_days = 30
    config.training_interval = 1.0
    config.execution_interval = 0.5
    config.circuit_breaker_seconds = 60
    config.stale_data_seconds = 30
    config.live_trading_enabled = False

    monkeypatch.setattr("backend.server.get_trading_connection", lambda: DummyConn())
    monkeypatch.setattr("backend.server.get_system_connection", lambda: DummyConn())
    monkeypatch.setattr("backend.server.PerformanceTracker", lambda: DummyTracker())
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr(
        "backend.server._exchange_snapshot",
        lambda config: {"balances": {}, "available_pairs": [], "recent_trades": []},
    )
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server._build_analytics_summary", lambda: {})
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.TRAINING_MANAGER",
        type("DummyTM", (), {"status_snapshot": lambda self: {}})(),
    )

    from backend.server import _response_payload

    payload = _response_payload()
    assert "performance" in payload
    assert payload["performance"]["execution_loop"]["count"] == 5
    assert payload["performance"]["execution_loop"]["avg_ms"] == 12.5
