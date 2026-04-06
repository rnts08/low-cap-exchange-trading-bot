# Backend Module Overview

## Configuration & Settings

- `backend/config.py` loads and persists `AppConfig` from `system.db`, including mode (`training`/`execution`), enabled exchanges/pairs, API keys, and risk limits.
- `persist_settings()` writes each field back to SQLite via `backend.db_system`, while `load_settings()` casts JSON and tuple fields back into the dataclass.
- Settings changes emitted by the frontend or CLI hit `backend.server.handle_settings_post()`; the manager saves credentials, toggles enabled exchanges/pairs (via `_build_enabled_pair_map()` so every dropdown selection is normalized), cheats the mode switch, and logs every action for auditability. The handler also owns the `/ws/prices` stub response so the UI can poll without hitting missing endpoints.

## Exchange Integration

- `backend/exchanges/base.py` defines the `ExchangeClient` interface (orderbook, balances, tickers, trades, execution).
- `backend/exchange_manager.py` exposes `ExchangeManager.contexts()` to feed every enabled exchange into the training/execution loops, plus helpers such as `available_pairs()`, `balance_summary()`, and `recent_trades()` that normalize tickers, asset names, and trade payloads so the rest of the system stays vendor‑agnostic.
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
- `backend/training.py` runs `simulate_ghost_trades()`, `compute_fee_slippage()`, and `compare_to_historical()` to infer how simulated trades align with live markets.
- `backend.algorithms` lets you register pluggable models; `TrainingManager._apply_algorithms()` iterates through the registry and stores the latest insight history used by the dashboard.
- `TrainingManager.status_snapshot()` also exposes `pair_summary`, `exchange_summary`, and `insight_history` so callers can visualize per-pair algorithm fit, multi-exchange coverage, and insight timelines without additional requests.
- `backend/history.py` helps reconstruct correction graphs from stored snapshots for the dashboard’s analytics panels.

## Session & Mode Management

- `backend/session_manager.py` keeps the CLI scripts/frontends synchronized with the current mode. `create_session_context()`, `snapshot_session_state()`, and `apply_training_metrics()` touch the `sessions` table so analytics and execution share metadata.
- `toggle_mode()` persists the desired mode/restricted pairs back into settings, and `track_mode_history()` streams recent session metadata for the dashboard.
- The training manager uses `Forestη` to set `state`, `paused`, and `insights` snapshots that the frontend polls `/api/training` for.

## Execution & Risk Control

- `backend/execution.py` plans trades from the normalized orderbook data, respects risk evaluations, and logs every decision; actual order placement remains optional unless execution mode is active.
- `backend/risk.py` and `backend.circuit_breakers.py` vertically slice the stop-loss, drawdown, and stale data rules. `evaluate_risk()` returns a boolean so `execution.wake_execution_loop()` can skip blocked pairs.
- Training mode can stay active while execution is paused: `TrainingManager._run()` checks `config.mode` and only runs when `training` is selected, so toggling execution doesn’t halt analytics.

## Auditability

- `backend/audit.py` records every user action, configuration change, and warnings/errors so you can replay decisions via the `audit_log` table. The dashboard fetches recent actions and displays them in the log panel.
- `backend/server.py` is the gateway: it calls `run_migrations()`, persists settings, starts `TrainingManager`, and serves `/api/status`, `/api/tickers`, `/ws/prices`, `/api/settings`, and `/api/training`.
- `backend.service.py` wraps the long-running loops for training and execution; `scripts/run_training.sh`/`run_execution.sh` proxy to it for easy container orchestration.

## Quick usage notes
- Run `docker compose up --build` to rebuild the app, `docker compose logs --tail 20` to inspect startup, and `docker compose down` when finished; the Compose stack mounts `/app/data` for persistent `system.db`/`trading.db`.
- Settings available via `/api/settings` include exchange credentials, enabled exchanges, enabled pairs, and mode; the dashboard polls `/api/status`/`/api/training` to stay in sync.
- Training stays active whenever any exchange has credentials; toggle execution/training mode (and pause/resume) from the UI, while the audit log tracks changes for later review.
