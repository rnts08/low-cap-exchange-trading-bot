from backend.risk import _compute_drawdown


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
