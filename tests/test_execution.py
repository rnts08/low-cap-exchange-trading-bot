from backend.execution import wake_execution_loop


class DummyClient:
    def __init__(self):
        self.executed = []

    def fetch_orderbook(self, pair):
        return {
            "pair": pair,
            "timestamp": 1234567890,
            "bids": [{"price": 1.0, "quantity": 10}],
            "asks": [{"price": 1.1, "quantity": 10}],
        }

    def execute_order(self, pair, side, price, quantity):
        self.executed.append((pair, side, price, quantity))
        return {"ok": True}


def test_wake_execution_loop_skips_live_orders_when_disabled(monkeypatch):
    client = DummyClient()
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr("backend.execution.write_market_snapshot", lambda *args, **kwargs: None)
    monkeypatch.setattr("backend.execution.log_action", lambda *args, **kwargs: None)
    wake_execution_loop(client, ("BTC/USDT",), 100.0, allow_live_orders=False)
    assert client.executed == []


def test_wake_execution_loop_places_orders_when_enabled(monkeypatch):
    client = DummyClient()
    monkeypatch.setattr("backend.execution.is_blocked", lambda pair: False)
    monkeypatch.setattr("backend.execution.evaluate_risk", lambda *args, **kwargs: True)
    monkeypatch.setattr("backend.execution.write_market_snapshot", lambda *args, **kwargs: None)
    monkeypatch.setattr("backend.execution.log_action", lambda *args, **kwargs: None)
    wake_execution_loop(client, ("BTC/USDT",), 100.0, allow_live_orders=True)
    assert len(client.executed) == 1
