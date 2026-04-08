"""Service entrypoints for training and execution loops."""

import argparse
import time

from backend.audit import log_action
from backend.config import AppConfig, load_settings, persist_settings
from backend.data_collector import DataCollector, collect_tick
from backend.execution import wake_execution_loop
from backend.exchange_manager import ExchangeManager
from backend.migrations import run_migrations
from backend.session_manager import create_session_context, snapshot_session_state
from backend.training import (
    simulate_ghost_trades,
    compute_fee_slippage,
    compare_to_historical,
)


def ensure_settings() -> AppConfig:
    """Guarantee that settings are persisted and return the config."""
    config = load_settings()
    persist_settings(config)
    return config


def require_credentials(config: AppConfig) -> None:
    """Ensure at least one exchange has credentials."""
    if not any(
        creds.get("api_key") and (creds.get("api_secret") or creds.get("api_key"))
        for creds in config.exchange_credentials.values()
    ):
        log_action("missing_credentials", {"mode": config.mode})
        raise RuntimeError(
            "At least one exchange requires API credentials before trading."
        )


def run_training_session(duration_seconds: int = 60) -> None:
    run_migrations()
    config = ensure_settings()
    require_credentials(config)
    manager = ExchangeManager(config)
    contexts = list(manager.contexts())
    if not contexts:
        raise RuntimeError("No exchange clients are available for training.")
    collectors = [
        DataCollector(ctx.client, ctx.pairs, config.training_interval)
        for ctx in contexts
    ]
    for collector in collectors:
        collector.start()
    session_id = create_session_context(
        "training",
        {"status": "running", "pairs": {ctx.name: ctx.pairs for ctx in contexts}},
    )
    log_action("start_training_session", {"duration": duration_seconds})
    start = time.time()
    try:
        while time.time() - start < duration_seconds:
            for ctx in contexts:
                for pair in ctx.pairs:
                    snapshot = collect_tick(ctx.client, pair)
                    ghost = simulate_ghost_trades(snapshot)
                    compute_fee_slippage([ghost])
                    list(compare_to_historical(pair, threshold=0.02))
            time.sleep(config.training_interval)
    finally:
        for collector in collectors:
            collector.stop()
            collector.join()
        log_action("end_training_session", {"duration": time.time() - start})
        snapshot_session_state(
            session_id,
            {
                "status": "completed",
                "duration": time.time() - start,
                "pairs": {ctx.name: ctx.pairs for ctx in contexts},
            },
        )


def run_execution_session(duration_seconds: int = 60) -> None:
    run_migrations()
    config = ensure_settings()
    require_credentials(config)
    manager = ExchangeManager(config)
    contexts = list(manager.contexts())
    if not contexts:
        raise RuntimeError("No exchange clients are available for execution.")
    log_action("start_execution_session", {"duration": duration_seconds})
    start = time.time()
    session_id = create_session_context(
        "execution",
        {"status": "running", "pairs": {ctx.name: ctx.pairs for ctx in contexts}},
    )
    try:
        while time.time() - start < duration_seconds:
            for ctx in contexts:
                wake_execution_loop(
                    ctx.client,
                    ctx.name,
                    ctx.pairs,
                    config.budget_per_pair,
                    max_drawdown=config.max_drawdown,
                    stale_data_seconds=config.stale_data_seconds,
                    circuit_breaker_seconds=config.circuit_breaker_seconds,
                    allow_live_orders=config.live_trading_enabled,
                )
            time.sleep(config.execution_interval)
    finally:
        log_action("end_execution_session", {"duration": time.time() - start})
        snapshot_session_state(
            session_id,
            {
                "status": "completed",
                "duration": time.time() - start,
                "pairs": {ctx.name: ctx.pairs for ctx in contexts},
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Nestex market maker service.")
    parser.add_argument("--mode", choices=("training", "execution"), required=True)
    parser.add_argument("--duration", type=int, default=60)
    args = parser.parse_args()

    if args.mode == "training":
        run_training_session(args.duration)
    else:
        run_execution_session(args.duration)


if __name__ == "__main__":
    main()
