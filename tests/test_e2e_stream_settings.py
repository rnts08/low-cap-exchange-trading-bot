import json
import threading
from http.server import HTTPServer
from urllib.request import Request, urlopen

from backend.api_client import ExchangeDescriptor
from backend.config import AppConfig
from backend.server import TradingStatusHandler


class DummyManager:
    def __init__(self, config):
        self.config = config

    def balance_summary(self):
        return {"nestex": {"BTC": {"available": 1.0, "locked": 0}}}

    def available_pairs(self):
        return [
            {"exchange": "nestex", "pair": "BTC/USDT"},
            {"exchange": "klingex", "pair": "SOL/USDT"},
        ]

    def recent_trades(self, limit_per_exchange=10):
        return []


class DummyTraining:
    def status_snapshot(self):
        return {
            "state": "running",
            "pairs": {"nestex": ("BTC/USDT",)},
            "cycle_summary": {
                "total_pairs": 1,
                "processed_pairs": 1,
                "failed_pairs": 0,
                "timestamp": 1775466000,
            },
        }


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


def _bootstrap_server(monkeypatch, config):
    monkeypatch.setattr("backend.server.load_settings", lambda: config)
    monkeypatch.setattr("backend.server.persist_settings", lambda _: None)
    monkeypatch.setattr("backend.server.ExchangeManager", DummyManager)
    monkeypatch.setattr("backend.server.TRAINING_MANAGER", DummyTraining())
    monkeypatch.setattr("backend.server._build_analytics_summary", lambda: {})
    monkeypatch.setattr("backend.server._collect_job_statuses", lambda: [])
    monkeypatch.setattr("backend.server.fetch_recent_actions", lambda limit=20: [])
    monkeypatch.setattr("backend.server.track_mode_history", lambda: iter([]))
    monkeypatch.setattr(
        "backend.server.get_trading_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr("backend.server.get_order_history", lambda limit=20: [])
    monkeypatch.setattr(
        "backend.server.get_system_connection", lambda: DummyConnection()
    )
    monkeypatch.setattr(
        "backend.server.available_exchanges",
        lambda: [
            ExchangeDescriptor(id="nestex", label="Nestex"),
            ExchangeDescriptor(id="klingex", label="KlingEx"),
        ],
    )
    monkeypatch.setattr("backend.server.log_action", lambda *_args, **_kwargs: None)


def test_e2e_ws_stream_emits_status_event(monkeypatch):
    config = AppConfig(
        mode="training",
        enabled_exchanges=("nestex",),
        exchange_credentials={"nestex": {"api_key": "key", "api_secret": "secret"}},
    )
    _bootstrap_server(monkeypatch, config)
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
        first = response.readline().decode().strip()
        second = response.readline().decode()
        response.close()
        assert first == "event: status"
        assert '"mode": "training"' in second
    finally:
        server.shutdown()
        thread.join()


def test_e2e_settings_mode_and_pair_workflow(monkeypatch):
    config = AppConfig(
        mode="training",
        enabled_exchanges=("nestex", "klingex"),
        exchange_credentials={
            "nestex": {"api_key": "key", "api_secret": "secret"},
            "klingex": {"api_key": "key", "api_secret": "secret"},
        },
        enabled_pairs={"nestex": ("BTC/USDT",), "klingex": ("SOL/USDT",)},
    )
    _bootstrap_server(monkeypatch, config)
    server = HTTPServer(("127.0.0.1", 0), TradingStatusHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        payload = {
            "mode": "execution",
            "enabled_exchanges": ["nestex", "klingex"],
            "enabled_pairs": ["nestex:BTC/USDT", "nestex:ETH/USDT"],
            "live_trading_enabled": False,
            "budget_per_pair": 55,
        }
        request = Request(
            f"http://127.0.0.1:{port}/api/settings",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = urlopen(request, timeout=5)
        body = json.load(response)
        assert body["success"] is True
        status = json.load(urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5))
        settings = status["settings"]
        assert status["mode"] == "execution"
        assert settings["enabled_pairs"]["nestex"] == ["BTC/USDT", "ETH/USDT"]
        assert settings["enabled_pairs"]["klingex"] == []
        assert settings["live_trading_enabled"] is False
        assert settings["budget_per_pair"] == 55
    finally:
        server.shutdown()
        thread.join()
