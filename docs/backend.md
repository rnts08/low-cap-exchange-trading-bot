# Backend Module Overview

## Configuration & Settings

- `backend/config.py` loads/validates settings from SQLite, environment, or config files.
- Provides `load_settings()` to hydrate mode parameters, API keys, risk limits, and `persist_settings()` for updates via frontend.
- Settings include training/execution flags, permitted trading pairs, automation knobs, historical data retention windows, and execution budget caps.

## Exchange Integration

- `backend/exchanges/base.py` defines `ExchangeClient` as an abstract interface for balances, orderbooks, tickers, and execution primitives.
- `backend/exchanges/nestex.py` implements the Nestex public (`/api/cg`) and private (`/api/v2`) endpoints, throttling private calls to the documented five-second minimum gap and returning real balances, tickers, orderbooks, trades, orders, and limit order placements (see `Private API Document v1.1.pdf` and the public API PDF for payload examples).
- `backend/api_client.py` acts as a factory (`get_exchange_client()`) so new exchange clients can be plugged in without touching the rest of the code.

## Database Layer

- `backend/db.py` sets up the SQLite schema via `initialize_schema()` and orchestrates connection pooling for background workers.
- Persists snapshots (`write_market_snapshot()`), trades, risk events, sessions, analytics results, and training epochs.
- Houses helper functions for reading historical price data and writing annotated ghost trade logs.

## Retention & Housekeeping

- `backend/retention.py` defines `purge_old_snapshots()`, `archive_completed_sessions()`, and `compact_database()` to keep the SQLite file bounded.
- Each background worker can call these routines on a schedule or when disk usage exceeds thresholds.

## Database Strategy

- `docs/database.md` outlines the `system.db` vs `trading.db` split, the migration runner, and the credentials check that gate real trading.

## Data Collection & Training Analytics

- `backend/data_collector.py` runs a continuous loop calling `collect_tick()` to fetch orderbooks, trades, and balances, storing normalized snapshots along with event metadata.
- `backend/training.py` consumes this data to `simulate_ghost_trades()`, `compute_fee_slippage()`, and `compare_to_historical()` to evaluate how simulated strategies track reality.
- `backend/history.py` provides utilities for looking up past snapshots, generating backpressure comparisons, and producing correction graphs for the dashboard.

## Session & Mode Management

- `backend/session_manager.py` keeps training and execution pipelines in sync.
- `create_session_context()` seeds a session record, `apply_training_metrics()` updates tuning parameters after training epochs, and `snapshot_session_state()` records mode toggles.
- Also provides `sync_training_state()`, `toggle_mode()`, and `track_mode_history()` helpers for frontend controls and CLI scripts.

## Execution & Risk Control

- `backend/execution.py` drives actual trading when in execution mode, calling `plan_trade()` based on the freshest analytics.
- `backend/risk.py` encapsulates `evaluate_risk()` logic (stop loss, max drawdown, stale data, budget exhaustion) and exposes hooks for logging risk events.
- `backend/circuit_breakers.py` tracks persistent conditions and provides `apply_circuit_breakers()` and `wake_execution_loop()` to pause or resume trading when thresholds are breached.

## Auditability

- `backend/audit.py` ensures each action is logged to `audit_log`, letting operators trace decisions and reproduce successes/failures.
- `backend/migrations.py`, `backend/db_system.py`, and `backend/db_trading.py` centralize schema creation per database, and `run_migrations()` is invoked before starting service or server to ensure idempotent table creation.

## Integration Endpoints

- Provide REST/WS endpoints for the frontend to query balances, training progress, execution status, and to trigger mode switches.
- CLI scripts (`scripts/run_training.sh`, `scripts/run_execution.sh`) load the appropriate mode and call into the session manager along with background workers.
- The lightweight HTTP server in `backend/server.py` exposes `/api/status` for the dashboard; `scripts/run_server.sh` boots it via the standard library so no external frameworks are required.
- `backend/server.py` also serves `/api/tickers` for fresh market discovery and `/api/settings` to persist API credentials and filter market pairs from the settings UI.
- `backend/service.py` orchestrates training/execution loops and is invoked by the shell scripts (and can be run directly via `python -m backend.service --mode training`).
