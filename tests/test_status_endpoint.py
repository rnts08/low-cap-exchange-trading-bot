import json
import threading
from http.server import HTTPServer
from urllib.request import Request, urlopen

import pytest

from backend.config import AppConfig
from backend.api_client import ExchangeDescriptor
from backend.server import TradingStatusHandler, _build_enabled_pair_map


class DummyManager:
    def __init__(self, config):
        self.config = config

    def balance_summary(self):
        return {"nestex": {"BTC": {"available": 1.5, "locked": 0}}}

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
    monkeypatch.setattr(
        "backend.server._build_analytics_summary", lambda: {"avg_slippage": 0.01}
    )
    monkeypatch.setattr(
        "backend.server._build_analytics_summary", lambda: {"avg_slippage": 0.01}
    )
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.get_trading_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr(
        "backend.server.get_system_connection", lambda: DummyConnection()
    )

    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        response = urlopen(f"http://127.0.0.1:{port}/api/status")
        payload = json.load(response)
        assert payload["mode"] == "training"
        assert payload["balances"]["nestex"]["BTC"]["available"] == pytest.approx(1.5)
        assert payload["recent_trades"][0]["pair"] == "BTC/USDT"
    finally:
        server.shutdown()
        thread.join()


def test_ws_prices_returns_sse_payload_when_requested(monkeypatch):
    config = AppConfig()
    config.mode = "training"
    config.enabled_exchanges = ("nestex",)
    config.exchange_credentials = {"nestex": {"api_key": "key", "api_secret": "secret"}}
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr("backend.server.run_migrations", lambda: None)
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.TRAINING_MANAGER", DummyTraining())
    monkeypatch.setattr(
        "backend.server._build_analytics_summary", lambda: {"avg_slippage": 0.01}
    )
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.get_trading_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr(
        "backend.server.get_system_connection", lambda: DummyConnection()
    )
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        request = Request(
            f"http://127.0.0.1:{port}/ws/prices?stream=1",
            headers={"Accept": "text/event-stream"},
        )
        response = urlopen(request, timeout=5)
        lines = [response.readline().decode() for _ in range(4)]
        chunk = "".join(lines)
        response.close()
        assert "event: status" in chunk
        assert '"mode": "training"' in chunk
    finally:
        server.shutdown()
        thread.join()


def test_ws_prices_returns_json_without_stream_param(monkeypatch):
    config = AppConfig()
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.TRAINING_MANAGER", DummyTraining())
    monkeypatch.setattr("backend.server._build_analytics_summary", lambda: {})
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.get_trading_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr(
        "backend.server.get_system_connection", lambda: DummyConnection()
    )
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        response = urlopen(f"http://127.0.0.1:{port}/ws/prices")
        payload = json.load(response)
        assert payload["success"] is True
        assert payload["streaming"] is False
    finally:
        server.shutdown()
        thread.join()


def test_build_enabled_pair_map_normalizes_pairs():
    raw_pairs = [
        "Nestex:btc/usdt",
        "nestex:ETH_USDT",
        "KlingEx:SOL-USDT",
        "unknown:FOO",
    ]
    result = _build_enabled_pair_map(
        raw_pairs, ["nestex", "klingex"], {"nestex", "klingex"}
    )
    assert result["nestex"] == ["BTC/USDT", "ETH/USDT"]
    assert result["klingex"] == ["SOL/USDT"]
    assert "unknown" not in result


def test_build_enabled_pair_map_respects_selected_exchanges():
    result = _build_enabled_pair_map([], ["nestex", "cexius"], {"nestex", "cexius"})
    assert "nestex" in result and result["nestex"] == []
    assert "cexius" in result


def test_status_reports_live_trading_disabled_by_default(monkeypatch):
    config = AppConfig()
    config.enabled_exchanges = ("nestex",)
    config.exchange_credentials = {"nestex": {"api_key": "key", "api_secret": "secret"}}
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr("backend.server.run_migrations", lambda: None)
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.TRAINING_MANAGER", DummyTraining())
    monkeypatch.setattr("backend.server._build_analytics_summary", lambda: {})
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.get_trading_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr(
        "backend.server.get_system_connection", lambda: DummyConnection()
    )
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        payload = json.load(urlopen(f"http://127.0.0.1:{port}/api/status"))
        assert payload["settings"]["live_trading_enabled"] is False
    finally:
        server.shutdown()
        thread.join()


def test_settings_post_updates_limits_and_circuit_breakers(monkeypatch):
    config = AppConfig(
        enabled_exchanges=("nestex",),
        exchange_credentials={"nestex": {"api_key": "key", "api_secret": "secret"}},
        enabled_pairs={"nestex": ("BTC/USDT",)},
    )
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr(
        "backend.server.available_exchanges",
        lambda: [
            ExchangeDescriptor(id="nestex", label="Nestex"),
            ExchangeDescriptor(id="klingex", label="KlingEx"),
        ],
    )
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.log_action", lambda *_args, **_kwargs: None)
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        payload = {
            "budget_per_pair": 77.5,
            "max_drawdown": 4.5,
            "retention_days": 45,
            "training_interval": 2.5,
            "execution_interval": 1.2,
            "circuit_breaker_seconds": 90,
            "stale_data_seconds": 55,
            "live_trading_enabled": True,
        }
        port = server.server_address[1]
        request = Request(
            f"http://127.0.0.1:{port}/api/settings",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = urlopen(request)
        body = json.load(response)
        assert body["success"] is True
        assert config.budget_per_pair == pytest.approx(77.5)
        assert config.max_drawdown == pytest.approx(4.5)
        assert config.retention_days == 45
        assert config.training_interval == pytest.approx(2.5)
        assert config.execution_interval == pytest.approx(1.2)
        assert config.circuit_breaker_seconds == 90
        assert config.stale_data_seconds == 55
        assert config.live_trading_enabled is True
    finally:
        server.shutdown()
        thread.join()


def test_settings_post_clears_deselected_pairs(monkeypatch):
    config = AppConfig(
        enabled_exchanges=("nestex", "klingex"),
        exchange_credentials={
            "nestex": {"api_key": "key", "api_secret": "secret"},
            "klingex": {"api_key": "key", "api_secret": "secret"},
        },
        enabled_pairs={
            "nestex": ("BTC/USDT", "ETH/USDT"),
            "klingex": ("SOL/USDT", "XRP/USDT"),
        },
    )
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr(
        "backend.server.available_exchanges",
        lambda: [
            ExchangeDescriptor(id="nestex", label="Nestex"),
            ExchangeDescriptor(id="klingex", label="KlingEx"),
        ],
    )
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.log_action", lambda *_args, **_kwargs: None)
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        payload = {
            "enabled_exchanges": ["nestex", "klingex"],
            "enabled_pairs": ["nestex:BTC/USDT"],
        }
        port = server.server_address[1]
        request = Request(
            f"http://127.0.0.1:{port}/api/settings",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = urlopen(request)
        body = json.load(response)
        assert body["success"] is True
        assert config.enabled_pairs["nestex"] == ("BTC/USDT",)
        assert config.enabled_pairs["klingex"] == ()
    finally:
        server.shutdown()
        thread.join()
