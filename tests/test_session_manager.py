from backend.config import AppConfig
from backend.session_manager import toggle_mode


def test_toggle_mode_accepts_exchange_pair_mapping(monkeypatch):
    config = AppConfig(
        mode="training",
        enabled_pairs={"nestex": ("BTC/USDT",)},
    )
    monkeypatch.setattr("backend.session_manager.load_settings", lambda: config)
    monkeypatch.setattr("backend.session_manager.persist_settings", lambda _cfg: None)
    monkeypatch.setattr("backend.session_manager.log_action", lambda *_args, **_kwargs: None)

    toggle_mode("execution", {"nestex": ["ETH/USDT"], "klingex": ("SOL/USDT",)})

    assert config.mode == "execution"
    assert config.enabled_pairs["nestex"] == ("ETH/USDT",)
    assert config.enabled_pairs["klingex"] == ("SOL/USDT",)


def test_toggle_mode_legacy_iterable_updates_nestex(monkeypatch):
    config = AppConfig(
        mode="training",
        enabled_pairs={"nestex": ("BTC/USDT",), "klingex": ("SOL/USDT",)},
    )
    monkeypatch.setattr("backend.session_manager.load_settings", lambda: config)
    monkeypatch.setattr("backend.session_manager.persist_settings", lambda _cfg: None)
    monkeypatch.setattr("backend.session_manager.log_action", lambda *_args, **_kwargs: None)

    toggle_mode("training", ["ETH/USDT", "XRP/USDT"])

    assert config.mode == "training"
    assert config.enabled_pairs["nestex"] == ("ETH/USDT", "XRP/USDT")
    assert config.enabled_pairs["klingex"] == ("SOL/USDT",)
