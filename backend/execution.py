"""Execution loop for real trades."""

from typing import Iterable, Dict

from backend.audit import log_action
from backend.circuit_breakers import apply_circuit_breakers, is_blocked
from backend.db_trading import write_market_snapshot
from backend.exchanges.base import ExchangeClient
from backend.risk import evaluate_risk


def plan_trade(client: ExchangeClient, pair: str, quantity: float, side: str, price: float) -> Dict[str, str]:
    """Create a trade plan entry and persist the snapshot."""
    snapshot = client.fetch_orderbook(pair)
    write_market_snapshot(pair, snapshot)
    trade_plan = {
        "pair": pair,
        "side": side,
        "price": f"{price:.8f}",
        "quantity": f"{quantity:.8f}",
    }
    log_action("plan_trade", trade_plan)
    return trade_plan


    log_action("plan_trade", trade_plan)


def wake_execution_loop(
    client: ExchangeClient,
    pairs: Iterable[str],
    budget_per_pair: float,
    *,
    stale_data_seconds: int = 30,
    circuit_breaker_seconds: int = 60,
) -> None:
    """Walk through pairs and execute trades respecting risk rules."""
    for pair in pairs:
        if is_blocked(pair):
            log_action("execution_blocked", {"pair": pair, "reason": "circuit_breaker"})
            continue
        if not evaluate_risk(pair, budget_per_pair, stale_data_seconds=stale_data_seconds):
            apply_circuit_breakers(pair, duration_seconds=circuit_breaker_seconds)
            log_action("execution_blocked", {"pair": pair, "reason": "risk"})
            continue
        trade_plan = plan_trade(client, pair, quantity=budget_per_pair / 10, side="buy", price=1.0)
        log_action("execute_trade", trade_plan)
        client.execute_order(pair, trade_plan["side"], float(trade_plan["price"]), float(trade_plan["quantity"]))
