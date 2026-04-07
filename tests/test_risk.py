from backend.risk import _compute_drawdown, evaluate_risk, record_risk_event


def test_compute_drawdown_from_snapshots():
    rows = [
        {
            "data": repr(
                {
                    "pair": "BTC/USDT",
                    "bids": {"95.0": 1},
                    "asks": {"96.0": 1},
                }
            )
        },
        {
            "data": repr(
                {
                    "pair": "BTC/USDT",
                    "bids": {"100.0": 1},
                    "asks": {"101.0": 1},
                }
            )
        },
    ]
    drawdown = _compute_drawdown(rows)
    assert drawdown is not None
    assert drawdown > 4.9


def test_compute_drawdown_returns_none_for_insufficient_data():
    rows = [
        {"data": repr({"pair": "BTC/USDT", "bids": {"100": 1}, "asks": {"101": 1}})}
    ]
    drawdown = _compute_drawdown(rows)
    assert drawdown is None


def test_compute_drawdown_handles_malformed_data():
    rows = [
        {"data": "invalid data"},
        {"data": repr({"pair": "BTC/USDT", "bids": {"100": 1}, "asks": {"101": 1}})},
        {"data": repr({"pair": "BTC/USDT", "bids": {"102": 1}, "asks": {"103": 1}})},
    ]
    drawdown = _compute_drawdown(rows)
    assert drawdown is not None


def test_evaluate_risk_returns_false_for_zero_budget(monkeypatch):
    monkeypatch.setattr("backend.risk.get_trading_connection", lambda: None)
    monkeypatch.setattr("backend.risk.record_risk_event", lambda *args, **kwargs: None)
    result = evaluate_risk("BTC/USDT", 0.0)
    assert result is False


def test_evaluate_risk_returns_true_when_no_data_but_budget_exists(monkeypatch):
    class DummyCursor:
        def execute(self, *args, **kwargs):
            pass

        def fetchone(self):
            return None

        def fetchall(self):
            return []

    class DummyConn:
        def cursor(self):
            return DummyCursor()

        def commit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr("backend.risk.get_trading_connection", lambda: DummyConn())
    monkeypatch.setattr("backend.risk.record_risk_event", lambda *args, **kwargs: None)
    result = evaluate_risk("BTC/USDT", 100.0, stale_data_seconds=30, max_drawdown=5.0)
    assert result is True
