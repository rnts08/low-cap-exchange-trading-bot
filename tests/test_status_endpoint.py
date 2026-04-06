import json
import threading
from http.server import HTTPServer
from urllib.request import urlopen

import pytest

from backend.config import AppConfig
from backend.server import TradingStatusHandler, _build_enabled_pair_map


class DummyManager:
    def __init__(self, config):
        self.config = config

    def balance_summary(self):
        return {"nestex": {"BTC": 1.5}}

    def available_pairs(self):
        return [{"exchange": "nestex", "pair": "BTC/USDT"}]

    def recent_trades(self, limit_per_exchange=10):
        return [
            {
                "exchange": "nestex",
                "pair": "BTC/USDT",
                "side": "buy",
                "price": 2.0,
                "quantity": 0.5,
                "timestamp": 123456,
            }
        ]


class DummyTraining:
    def status_snapshot(self):
        return {"state": "running", "insights": [], "pairs": {}}


class DummyCursor:
    def execute(self, *args, **kwargs):
        return None

    def fetchall(self):
        return []

    def fetchone(self):
        return None


class DummyConnection:
    def cursor(self):
        return DummyCursor()

    def close(self):
        return None


def test_status_endpoint_serves_normalized_json(monkeypatch):
    config = AppConfig()
    config.mode = "training"
    config.enabled_exchanges = ("nestex",)
    config.exchange_credentials = {"nestex": {"api_key": "key", "api_secret": "secret"}}

    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr("backend.server.run_migrations", lambda: None)
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.TRAINING_MANAGER", DummyTraining())
    monkeypatch.setattr("backend.server._build_analytics_summary", lambda: {"avg_slippage": 0.01})
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server.get_trading_connection", lambda: DummyConnection())
    monkeypatch.setattr("backend.server.get_system_connection", lambda: DummyConnection())

    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        response = urlopen(f"http://127.0.0.1:{port}/api/status")
        payload = json.load(response)
        assert payload["mode"] == "training"
        assert payload["balances"]["nestex"]["BTC"] == pytest.approx(1.5)
        assert payload["recent_trades"][0]["pair"] == "BTC/USDT"
    finally:
        server.shutdown()
        thread.join()


def test_build_enabled_pair_map_normalizes_pairs():
    raw_pairs = ["Nestex:btc/usdt", "nestex:ETH_USDT", "KlingEx:SOL-USDT", "unknown:FOO"]
    result = _build_enabled_pair_map(raw_pairs, ["nestex", "klingex"], {"nestex", "klingex"})
    assert result["nestex"] == ["BTC/USDT", "ETH/USDT"]
    assert result["klingex"] == ["SOL/USDT"]
    assert "unknown" not in result


def test_build_enabled_pair_map_respects_selected_exchanges():
    result = _build_enabled_pair_map([], ["nestex", "cexius"], {"nestex", "cexius"})
    assert "nestex" in result and result["nestex"] == []
    assert "cexius" in result
