"""Training analytics helpers."""

import ast
from typing import Dict, Iterable, Any

from backend.audit import log_action
from backend.db_trading import get_trading_connection
from backend.orderbook import normalize_orderbook, best_prices


def simulate_ghost_trades(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Create mock execution results for training comparison."""
    normalized = normalize_orderbook(snapshot, pair=snapshot.get("pair"))
    predicted, actual = best_prices(normalized)
    if predicted is None or actual is None:
        raise ValueError("orderbook missing best bid/ask")
    record_training_metric(normalized["pair"], "ghost_slippage", actual - predicted)
    log_action(
        "simulate_ghost_trades",
        {"pair": snapshot["pair"], "predicted": predicted, "actual": actual},
    )
    return {
        "pair": normalized["pair"],
        "predicted_price": predicted,
        "actual_price": actual,
        "timestamp": normalized["timestamp"],
    }


def compute_fee_slippage(trades: Iterable[Dict[str, Any]]) -> Dict[str, float]:
    """Compute rolling fee and slippage summary."""
    trade_list = list(trades)
    total_slippage = 0.0
    count = 0
    for trade in trade_list:
        total_slippage += trade["actual_price"] - trade["predicted_price"]
        count += 1
    avg = total_slippage / max(count, 1)
    target_pair = trade_list[0]["pair"] if trade_list else "global"
    record_training_metric(target_pair, "avg_slippage", avg)
    log_action("compute_fee_slippage", {"pair": target_pair, "value": avg})
    return {"avg_slippage": avg}


def compare_to_historical(pair: str, threshold: float) -> Iterable[Dict[str, Any]]:
    """Yield historical snapshots deviating beyond a threshold."""
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT data FROM snapshots WHERE pair = ? ORDER BY timestamp DESC LIMIT 100",
        (pair,),
    )
    rows = cursor.fetchall()
    conn.close()
    for row in rows:
        data = normalize_orderbook(ast.literal_eval(row["data"]))
        bid, ask = best_prices(data)
        if bid is None or ask is None:
            continue
        if abs(bid - ask) > threshold:
            yield data


def record_training_metric(pair: str, metric: str, value: float) -> None:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO analytics (pair, metric, value) VALUES (?, ?, ?)",
        (pair, metric, f"{value:.8f}"),
    )
    conn.commit()
    conn.close()
