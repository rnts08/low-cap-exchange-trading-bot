import pytest
from backend.db_trading import (
    write_order,
    get_pending_orders,
    get_order_history,
    update_order_status,
)


def test_write_order_creates_record(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.db_trading.TRADING_DB_PATH", tmp_path / "test.db")
    from backend.db_trading import initialize_trading_schema

    initialize_trading_schema()
    order_id = write_order(
        exchange="nestex",
        pair="BTC/USDT",
        side="buy",
        price=50000.0,
        quantity=0.1,
        order_id="ext-123",
        raw={"ok": True},
    )
    assert order_id > 0


def test_get_pending_orders_returns_pending(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.db_trading.TRADING_DB_PATH", tmp_path / "test.db")
    from backend.db_trading import initialize_trading_schema

    initialize_trading_schema()
    write_order("nestex", "BTC/USDT", "buy", 50000.0, 0.1, order_id="ext-1")
    write_order("nestex", "ETH/USDT", "sell", 3000.0, 1.0, order_id="ext-2")
    pending = get_pending_orders()
    assert len(pending) == 2


def test_update_order_status_changes_status(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.db_trading.TRADING_DB_PATH", tmp_path / "test.db")
    from backend.db_trading import initialize_trading_schema

    initialize_trading_schema()
    order_id = write_order("nestex", "BTC/USDT", "buy", 50000.0, 0.1)
    update_order_status(order_id, "filled", filled_price=50000.0, filled_quantity=0.1)
    history = get_order_history(limit=10)
    filled = [o for o in history if o["id"] == order_id]
    assert len(filled) == 1
    assert filled[0]["status"] == "filled"
    assert filled[0]["filled_price"] == "50000.0"
