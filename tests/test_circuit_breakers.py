import pytest
from datetime import datetime, timedelta

from backend.circuit_breakers import apply_circuit_breakers, is_blocked, _ACTIVE_BREAKS


def test_apply_circuit_breaker_activates(monkeypatch):
    monkeypatch.setattr(
        "backend.circuit_breakers._record_breaker_event", lambda *args, **kwargs: None
    )
    _ACTIVE_BREAKS.clear()
    apply_circuit_breakers("BTC/USDT", duration_seconds=60)
    assert is_blocked("BTC/USDT")


def test_is_blocked_returns_false_after_expiry(monkeypatch):
    monkeypatch.setattr(
        "backend.circuit_breakers._record_breaker_event", lambda *args, **kwargs: None
    )
    _ACTIVE_BREAKS.clear()
    apply_circuit_breakers("ETH/USDT", duration_seconds=1)
    import time

    time.sleep(1.1)
    assert not is_blocked("ETH/USDT")


def test_is_blocked_returns_false_for_unknown_pair():
    _ACTIVE_BREAKS.clear()
    assert not is_blocked("UNKNOWN/Pair")


def test_circuit_breaker_multiple_pairs(monkeypatch):
    monkeypatch.setattr(
        "backend.circuit_breakers._record_breaker_event", lambda *args, **kwargs: None
    )
    _ACTIVE_BREAKS.clear()
    apply_circuit_breakers("BTC/USDT", duration_seconds=60)
    apply_circuit_breakers("ETH/USDT", duration_seconds=60)
    assert is_blocked("BTC/USDT")
    assert is_blocked("ETH/USDT")
    apply_circuit_breakers("BTC/USDT", duration_seconds=60)
    apply_circuit_breakers("ETH/USDT", duration_seconds=60)
    assert is_blocked("BTC/USDT")
    assert is_blocked("ETH/USDT")
    _ACTIVE_BREAKS.clear()
