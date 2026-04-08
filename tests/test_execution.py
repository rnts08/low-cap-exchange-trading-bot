from backend.execution import wake_execution_loop, plan_trade


class DummyClient:
    def __init__(self, orderbook_price=1.0):
        self.executed = []
        self.orderbook_price = orderbook_price

    def fetch_orderbook(self, pair):
        price = self.orderbook_price
        return {
            "pair": pair,
            "timestamp": 1234567890,
            "bids": [{"price": price * 0.99, "quantity": 10}],
            "asks": [{"price": price * 1.01, "quantity": 10}],
        }

    def execute_order(self, pair, side, price, quantity):
        self.executed.append((pair, side, price, quantity))
        return {"ok": True}


def test_wake_execution_loop_skips_live_orders_when_disabled(monkeypatch):
    client = DummyClient(orderbook_price=100.0)
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "backend.execution.write_market_snapshot", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("backend.execution.log_action", lambda *args, **kwargs: None)
    monkeypatch.setattr("backend.execution.write_order", lambda **kwargs: 1)
    wake_execution_loop(
        client, "nestex", ("BTC/USDT",), budget_per_pair=100.0, allow_live_orders=False
    )
    assert client.executed == []


def test_wake_execution_loop_places_orders_when_enabled(monkeypatch):
    client = DummyClient(orderbook_price=100.0)
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "backend.execution.write_market_snapshot", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("backend.execution.log_action", lambda *args, **kwargs: None)
    monkeypatch.setattr("backend.execution.write_order", lambda **kwargs: 1)
    wake_execution_loop(
        client, "nestex", ("BTC/USDT",), budget_per_pair=100.0, allow_live_orders=True
    )
    assert len(client.executed) == 1
    pair, side, price, quantity = client.executed[0]
    assert pair == "BTC/USDT"
    assert side == "buy"


def test_wake_execution_loop_uses_budget_for_quantity_calculation(monkeypatch):
    client = DummyClient(orderbook_price=100.0)
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "backend.execution.write_market_snapshot", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("backend.execution.log_action", lambda *args, **kwargs: None)
    monkeypatch.setattr("backend.execution.write_order", lambda **kwargs: 1)
    budget = 100.0
    wake_execution_loop(
        client, "nestex", ("BTC/USDT",), budget_per_pair=budget, allow_live_orders=True
    )
    pair, side, price, quantity = client.executed[0]
    expected_quantity = budget / price
    assert abs(quantity - expected_quantity) < 0.0001


def test_wake_execution_loop_skips_when_orderbook_empty(monkeypatch):
    client = DummyClient()
    client.fetch_orderbook = lambda pair: {
        "pair": pair,
        "timestamp": 1234567890,
        "bids": [],
        "asks": [],
    }
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "backend.execution.write_market_snapshot", lambda *args, **kwargs: None
    )
    actions = []
    monkeypatch.setattr(
        "backend.execution.log_action",
        lambda action, data: actions.append((action, data)),
    )
    wake_execution_loop(
        client, "nestex", ("BTC/USDT",), budget_per_pair=100.0, allow_live_orders=True
    )
    assert client.executed == []
    assert any(action == "execution_skipped" for action, _ in actions)
