import pytest

from backend.config import AppConfig
from backend.exchange_manager import ExchangeManager, _pairs_from_balances


class DummyClient:
    def __init__(self, balances=None, tickers=None, trades=None):
        self._balances = balances or {}
        self._tickers = tickers or []
        self._trades = trades or []

    def fetch_balances(self):
        return self._balances

    def fetch_tickers(self):
        return self._tickers

    def fetch_trades(self):
        return self._trades


def make_config():
    return AppConfig(
        enabled_exchanges=("test",),
        exchange_credentials={"test": {"api_key": "abc", "api_secret": "xyz"}},
        enabled_pairs={"test": ("BTC/USDT", "ETH/USDT")},
    )


def test_available_pairs_dedup_and_normalization(monkeypatch):
    config = make_config()
    client = DummyClient(
        tickers=[
            {"pair": "BTC/USDT"},
            {"pair": "eth/usdt"},
            {"market": "XLM-USDT"},
            {"ticker_id": "ada_usdt"},
            {"pair": "BTC/USDT"},
        ],
    )
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    pairs = manager.available_pairs()
    assert pairs == [
        {"exchange": "test", "pair": "ADA/USDT"},
        {"exchange": "test", "pair": "BTC/USDT"},
        {"exchange": "test", "pair": "ETH/USDT"},
        {"exchange": "test", "pair": "XLM/USDT"},
    ]


def test_balance_summary_normalizes_asset_names(monkeypatch):
    config = make_config()
    client = DummyClient(
        balances={
            "btc": {"available": "1.2345", "locked": 0},
            "Eth": {"available": 2, "locked": 0},
        }
    )
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    summary = manager.balance_summary()
    assert summary["test"]["BTC"]["available"] == pytest.approx(1.2345)
    assert summary["test"]["ETH"]["available"] == pytest.approx(2)


def test_recent_trades_normalizes_prices_and_quantities(monkeypatch):
    config = make_config()
    client = DummyClient(
        trades=[
            {
                "pair": "btc/usdt",
                "side": "Buy",
                "price": "1.5",
                "qty": "0.5",
                "timestamp": 123,
            },
            {
                "pair": "eth/usdt",
                "side": "sell",
                "amount": 0.2,
                "rate": "0.2",
                "timestamp": 124,
            },
        ]
    )
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    trades = manager.recent_trades(limit_per_exchange=2)
    assert len(trades) == 2
    assert trades[0]["pair"] == "BTC/USDT"
    assert trades[0]["price"] == pytest.approx(1.5)
    assert trades[0]["quantity"] == pytest.approx(0.5)
    assert trades[1]["pair"] == "ETH/USDT"
    assert trades[1]["side"] == "sell"


def test_pairs_from_balances_respects_existing_and_prefers_positive(monkeypatch):
    balances = {"btc": 0.2, "eth": 0}
    tickers = [
        {"pair": "BTC/USDT"},
        {"pair": "ETH/USDT"},
        {"pair": "ADA/USDT"},
    ]
    client = DummyClient(balances=balances, tickers=tickers)
    additions = _pairs_from_balances(client, ("ADA/USDT",))
    assert additions == ["BTC/USDT"]


def test_contexts_respects_selected_pairs(monkeypatch):
    config = AppConfig(
        enabled_exchanges=("test",),
        exchange_credentials={"test": {"api_key": "abc"}},
        enabled_pairs={"test": ("BTC/USDT",)},
    )
    client = DummyClient(balances={"ETH": 1}, tickers=[{"pair": "ETH/USDT"}])
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    contexts = list(manager.contexts())
    assert contexts[0].pairs == ("BTC/USDT",)


def test_contexts_explicit_empty_pairs_remain_inactive(monkeypatch):
    config = AppConfig(
        enabled_exchanges=("test",),
        exchange_credentials={"test": {"api_key": "abc"}},
        enabled_pairs={"test": ()},
    )
    client = DummyClient(balances={"BTC": 2}, tickers=[{"pair": "BTC/USDT"}])
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    contexts = list(manager.contexts())
    assert len(contexts) == 1
    assert contexts[0].pairs == ()


def test_contexts_defaults_to_balance_pairs_when_unconfigured(monkeypatch):
    config = AppConfig(
        enabled_exchanges=("test",),
        exchange_credentials={"test": {"api_key": "abc"}},
        enabled_pairs={},
    )
    client = DummyClient(
        balances={"btc": 1.25, "eth": 0},
        tickers=[{"pair": "BTC/USDT"}, {"pair": "ETH/USDT"}, {"pair": "ADA/USDT"}],
    )
    monkeypatch.setattr(
        "backend.exchange_manager.get_exchange_client", lambda name, creds: client
    )
    manager = ExchangeManager(config)
    contexts = list(manager.contexts())
    assert contexts[0].pairs == ("BTC/USDT",)
