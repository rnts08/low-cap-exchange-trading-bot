"""Service entrypoints for training and execution loops."""

import argparse
import time
from typing import Iterable

from backend.audit import log_action
from backend.api_client import get_exchange_client
from backend.config import AppConfig, load_settings, persist_settings
from backend.data_collector import DataCollector, collect_tick
from backend.execution import wake_execution_loop
from backend.migrations import run_migrations
from backend.session_manager import create_session_context, snapshot_session_state
from backend.training import simulate_ghost_trades, compute_fee_slippage, compare_to_historical


def ensure_settings() -> AppConfig:
    """Guarantee that settings are persisted and return the config."""
    config = load_settings()
    persist_settings(config)
    return config


def require_credentials(config: AppConfig) -> None:
    """Ensure Nestex API credentials are set before touching the exchange."""
    if not config.api_key or not config.api_secret:
        log_action("missing_credentials", {"mode": config.mode})
        raise RuntimeError("Nestex API key and secret are required to start trading.")


def hydrate_pairs_from_market(config: AppConfig, client) -> Iterable[str]:
    """Populate enabled pairs using the public tickers if the list is empty or default."""
    canonical = tuple(pair.upper() for pair in config.enabled_pairs or ())
    if canonical and canonical != ("NEX/USDT",):
        return config.enabled_pairs
    raw = client.fetch_tickers()
    pairs = tuple(
        ticker.get("ticker_id", "").replace("_", "/")
        for ticker in raw
        if ticker.get("ticker_id")
    )
    if pairs:
        config.enabled_pairs = pairs
        persist_settings(config)
    return config.enabled_pairs


def run_training_session(duration_seconds: int = 60) -> None:
    run_migrations()
    config = ensure_settings()
    require_credentials(config)
    client = get_exchange_client(
        "nestex",
        {"api_key": config.api_key, "api_secret": config.api_secret},
    )
    hydrate_pairs_from_market(config, client)
    collector = DataCollector(client, config.enabled_pairs, config.training_interval)
    collector.start()
    session_id = create_session_context(
        "training",
        {"status": "running", "pairs": config.enabled_pairs},
    )
    log_action("start_training_session", {"duration": duration_seconds})
    start = time.time()
    try:
        while time.time() - start < duration_seconds:
            for pair in config.enabled_pairs:
                snapshot = collect_tick(client, pair)
                ghost = simulate_ghost_trades(snapshot)
                compute_fee_slippage([ghost])
                list(compare_to_historical(pair, threshold=0.02))
            time.sleep(config.training_interval)
    finally:
        collector.stop()
        collector.join()
        log_action("end_training_session", {"duration": time.time() - start})
        snapshot_session_state(
            session_id,
            {"status": "completed", "duration": time.time() - start, "pairs": config.enabled_pairs},
        )


def run_execution_session(duration_seconds: int = 60) -> None:
    run_migrations()
    config = ensure_settings()
    require_credentials(config)
    client = get_exchange_client(
        "nestex",
        {"api_key": config.api_key, "api_secret": config.api_secret},
    )
    log_action("start_execution_session", {"duration": duration_seconds})
    start = time.time()
    session_id = create_session_context(
        "execution",
        {"status": "running", "pairs": config.enabled_pairs},
    )
    try:
        while time.time() - start < duration_seconds:
            wake_execution_loop(client, config.enabled_pairs, config.budget_per_pair)
            time.sleep(config.execution_interval)
    finally:
        log_action("end_execution_session", {"duration": time.time() - start})
        snapshot_session_state(
            session_id,
            {"status": "completed", "duration": time.time() - start, "pairs": config.enabled_pairs},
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
