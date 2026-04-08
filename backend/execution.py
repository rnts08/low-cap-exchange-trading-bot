"""Execution loop for real trades."""

from typing import Iterable, Dict

from backend.audit import log_action
from backend.circuit_breakers import apply_circuit_breakers, is_blocked
from backend.db_trading import write_market_snapshot, write_order, update_order_status
from backend.exchanges.base import ExchangeClient
from backend.orderbook import normalize_orderbook
from backend.risk import evaluate_risk


def plan_trade(
    client: ExchangeClient,
    exchange: str,
    pair: str,
    quantity: float,
    side: str,
    price: float,
) -> Dict[str, str]:
    """Create a trade plan entry and persist the snapshot."""
    snapshot = normalize_orderbook(client.fetch_orderbook(pair), pair=pair)
    write_market_snapshot(pair, snapshot)
    trade_plan = {
        "pair": pair,
        "side": side,
        "price": f"{price:.8f}",
        "quantity": f"{quantity:.8f}",
    }
    log_action("plan_trade", trade_plan)
    return trade_plan


def wake_execution_loop(
    client: ExchangeClient,
    exchange: str,
    pairs: Iterable[str],
    budget_per_pair: float,
    *,
    max_drawdown: float = 5.0,
    stale_data_seconds: int = 30,
    circuit_breaker_seconds: int = 60,
    allow_live_orders: bool = False,
) -> None:
    """Walk through pairs and execute trades respecting risk rules."""
    for pair in pairs:
        if is_blocked(pair):
            log_action("execution_blocked", {"pair": pair, "reason": "circuit_breaker"})
            continue
        if not evaluate_risk(
            pair,
            budget_per_pair,
            max_drawdown=max_drawdown,
            stale_data_seconds=stale_data_seconds,
        ):
            apply_circuit_breakers(pair, duration_seconds=circuit_breaker_seconds)
            log_action("execution_blocked", {"pair": pair, "reason": "risk"})
            continue
        orderbook = normalize_orderbook(client.fetch_orderbook(pair), pair=pair)
        if not orderbook.get("bids") or not orderbook.get("asks"):
            log_action("execution_skipped", {"pair": pair, "reason": "no_orderbook"})
            continue
        best_bid = orderbook["bids"][0]["price"]
        best_ask = orderbook["asks"][0]["price"]
        mid_price = (best_bid + best_ask) / 2
        quantity = budget_per_pair / mid_price
        trade_plan = plan_trade(
            client, exchange, pair, quantity=quantity, side="buy", price=mid_price
        )
        if not allow_live_orders:
            log_action(
                "execute_trade_skipped",
                {**trade_plan, "reason": "live_trading_disabled"},
            )
            continue
        log_action("execute_trade", trade_plan)
        try:
            result = client.execute_order(
                pair,
                trade_plan["side"],
                float(trade_plan["price"]),
                float(trade_plan["quantity"]),
            )
            order_id_str = result.get("order_id") if isinstance(result, dict) else None
            db_order_id = write_order(
                exchange=exchange,
                pair=pair,
                side=trade_plan["side"],
                price=float(trade_plan["price"]),
                quantity=float(trade_plan["quantity"]),
                order_id=order_id_str,
                raw=result,
            )
            log_action(
                "order_placed",
                {"order_id": db_order_id, "exchange_order_id": order_id_str},
            )
        except Exception as exc:
            log_action("order_failed", {"pair": pair, "error": str(exc)})
