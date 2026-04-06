# Backend Module Overview

## Configuration & Settings

- `backend/config.py` loads and persists `AppConfig` from `system.db`, including mode (`training`/`execution`), enabled exchanges/pairs, API keys, and risk limits.
- `persist_settings()` writes each field back to SQLite via `backend.db_system`, while `load_settings()` casts JSON and tuple fields back into the dataclass.
- Settings changes emitted by the frontend or CLI hit `backend.server.handle_settings_post()`; the handler now persists credentials, enabled exchanges/pairs, mode, budget/retention intervals, circuit-breaker timing (`circuit_breaker_seconds`, `stale_data_seconds`), and the live-order safety switch (`live_trading_enabled`) from one normalized payload.

## Exchange Integration

- `backend/exchanges/base.py` defines the `ExchangeClient` interface (orderbook, balances, tickers, trades, execution).
- `backend/exchange_manager.py` exposes `ExchangeManager.contexts()` to feed every enabled exchange into the training/execution loops, plus helpers such as `available_pairs()`, `balance_summary()`, and `recent_trades()` that normalize tickers, asset names, and trade payloads so the rest of the system stays vendor‑agnostic.
- Pair activation is explicit: if an exchange has saved selections, only those pairs are trained; if it has no saved list yet, contexts fall back to balance-backed pairs for safe defaults.
- Concrete clients such as `backend/exchanges/nestex.py` and `backend/exchanges/cexius.py` register themselves via `backend.api_client.register_exchange`, reuse the shared `normalize_pair()` helper, and throttle/compose requests according to each exchange’s documentation.

## Database Layer

- `backend/db_system.py` and `backend/db_trading.py` each expose `get_*_connection()` helpers and `initialize_*_schema()` functions that `backend.migrations.run_migrations()` calls before any service logic runs.
- Trading snapshots, analytics, trades, and risk events strictly live in `trading.db`, while `settings`, `sessions`, and `audit_log` belong to `system.db`.
- `backend/data_collector.write_market_snapshot()` writes normalized tick snapshots so downstream analytics can compare ghost trades to historical data later.

## Retention & Housekeeping

- `backend/retention.py` exposes `purge_old_snapshots()`, `archive_completed_sessions()`, and `compact_database()` so you can wire CLI/workers to rotate old market data without touching system metadata.
- Auditing/risk/training metrics are append-only, giving you a reliable trail even when the data collector prunes snapshots beyond the retention window.

## Training & Analytics

- `backend/data_collector.py` provides `collect_tick(client, pair)`; the training manager calls this for every enabled pair before passing snapshots into analytics helpers.
- `backend/orderbook.py` normalizes every vendor orderbook shape (price maps, arrays, dict levels) before snapshots hit analytics/risk/execution logic, so algorithms and dashboards stay exchange-agnostic.
- `backend/training.py` runs `simulate_ghost_trades()`, `compute_fee_slippage()`, and `compare_to_historical()` to infer how simulated trades align with live markets.
- `backend.algorithms` lets you register pluggable models; `TrainingManager._apply_algorithms()` iterates through the registry and stores the latest insight history used by the dashboard.
- `TrainingManager.status_snapshot()` also exposes `pair_summary`, `exchange_summary`, and `insight_history` so callers can visualize per-pair algorithm fit, multi-exchange coverage, and insight timelines without additional requests.
- Training snapshots now also include `ghost_trades` and `ghost_alignment`, linking ghost price capture with the latest matching real trade and the best algorithm-side suggestion for UI comparison cards.
- `backend/history.py` helps reconstruct correction graphs from stored snapshots for the dashboard’s analytics panels.

## Session & Mode Management

- `backend/session_manager.py` keeps the CLI scripts/frontends synchronized with the current mode. `create_session_context()`, `snapshot_session_state()`, and `apply_training_metrics()` touch the `sessions` table so analytics and execution share metadata.
- `toggle_mode()` persists the desired mode/restricted pairs back into settings, and `track_mode_history()` streams recent session metadata for the dashboard.
- The training manager surfaces `state`, `paused`, `pairs`, summaries, and insights that the frontend polls from `/api/training` and `/api/status`.

## Execution & Risk Control

- `backend/execution.py` plans trades from normalized orderbooks, applies risk checks, and activates per-pair circuit breakers with configurable duration.
- `backend/risk.py` and `backend.circuit_breakers.py` enforce stale-data and budget checks. `evaluate_risk()` returns a boolean so `execution.wake_execution_loop()` can skip blocked pairs.
- Live order placement is gated by `live_trading_enabled` (defaults to `False`); when disabled, execution still runs planning/risk checks but logs `execute_trade_skipped` instead of sending orders.
- Training mode can stay active while execution is paused: `TrainingManager._run()` checks `config.mode` and only runs when `training` is selected, so toggling execution doesn’t halt analytics.

## Auditability

- `backend/audit.py` records every user action, configuration change, and warnings/errors so you can replay decisions via the `audit_log` table. The dashboard fetches recent actions and displays them in the log panel.
- `backend/server.py` is the gateway: it calls `run_migrations()`, persists settings, starts `TrainingManager`, and serves `/api/status`, `/api/tickers`, `/ws/prices` (SSE via `?stream=1`), `/api/settings`, and `/api/training`.
- `backend.service.py` wraps the long-running loops for training and execution; `scripts/run_training.sh`/`run_execution.sh` proxy to it for easy container orchestration.

## Quick usage notes
- Run `docker compose up --build` to rebuild the app, `docker compose logs --tail 20` to inspect startup, and `docker compose down` when finished; the Compose stack mounts `/app/data` for persistent `system.db`/`trading.db`.
- Settings available via `/api/settings` include exchange credentials, enabled exchanges/pairs, mode, intervals, and circuit-breaker/risk timing controls; the dashboard polls `/api/status`/`/api/training` to stay in sync.
- Training stays active whenever any exchange has credentials; toggle execution/training mode (and pause/resume) from the UI, while the audit log tracks changes for later review.
