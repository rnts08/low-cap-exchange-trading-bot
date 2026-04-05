# TODO

## Stage 1: Architecture & Data Model
- [x] Capture the training/execution lifecycle, data flows, and persistence expectations.
  - Files: `docs/architecture.md`
  - Functions: `describe_training_pipeline()`, `describe_execution_pipeline()`, `map_data_flows()`
- [x] Define database separation and migration policy.
  - Files: `docs/database.md`
  - Content: `system.db` vs `trading.db`, idempotent migrations, credential gating at startup

## Stage 2: Backend Modules
- [x] Build configuration, API access, and data persistence foundations.
  - Files: `backend/config.py`, `backend/api_client.py`, `backend/db_system.py`, `backend/db_trading.py`
  - Functions: `load_settings()`, `persist_settings()`, `get_exchange_client()`, `initialize_system_schema()`, `initialize_trading_schema()`
- [x] Abstract exchange clients to support multiple providers.
  - Files: `backend/exchanges/base.py`, `backend/exchanges/nestex.py`, `backend/exchanges/cexius.py`
  - Functions: `ExchangeClient.fetch_orderbook()`, `ExchangeClient.fetch_balances()`, `ExchangeClient.execute_order()`
- [x] Hook Nestex public/private APIs for real data and throttling.
  - Files: `backend/exchanges/nestex.py`, `backend/service.py`, `docs/backend.md`
  - Functions: `fetch_tickers()`, `fetch_trades()`, `execute_order()`, `hydrate_pairs_from_market()`
- [x] Add idempotent migration stage for both databases.
  - Files: `backend/db_system.py`, `backend/db_trading.py`, `backend/migrations.py`
  - Functions: `initialize_system_schema()`, `initialize_trading_schema()`, `run_migrations()`
- [x] Implement audit logging for every action.
  - Files: `backend/audit.py`, `backend/session_manager.py`, `backend/data_collector.py`, `backend/execution.py`, `backend/training.py`, `backend/retention.py`, `backend/config.py`
  - Functions: `log_action()`, `fetch_recent_actions()`
- [x] Build online/offline persistence utilities and housekeeping.
  - Files: `backend/retention.py`
  - Functions: `purge_old_snapshots()`, `archive_completed_sessions()`, `compact_database()`
- [x] Implement continuous market data capture + analytics for training mode.
  - Files: `backend/data_collector.py`, `backend/training.py`, `backend/history.py`
  - Functions: `collect_tick()`, `simulate_ghost_trades()`, `compute_fee_slippage()`, `compare_to_historical()`, `record_training_metric()`
- [x] Implement stateful training session manager.
  - Files: `backend/session_manager.py`
  - Functions: `create_session_context()`, `apply_training_metrics()`, `snapshot_session_state()`
- [x] Implement execution mode, circuit breakers, and trade control.
  - Files: `backend/execution.py`, `backend/risk.py`, `backend/circuit_breakers.py`
  - Functions: `plan_trade()`, `evaluate_risk()`, `apply_circuit_breakers()`, `wake_execution_loop()`, `record_risk_event()`, `is_blocked()`
- [x] Keep analytics + execution data synchronized.
  - Files: `backend/session_manager.py`
  - Functions: `sync_training_state()`, `toggle_mode()`, `track_mode_history()`
- [x] Require Nestex credentials before data collection/trades.
  - Files: `backend/service.py`, `backend/config.py`
  - Functions: `require_credentials()`, `ensure_settings()`

## Stage 3: Frontend Interfaces
- [x] Create dashboard view for balances, P&L, graphs, training status, API health.
  - Files: `frontend/index.html`, `frontend/styles.css`, `frontend/app.js`, `frontend/dashboard.js`
  - Functions/behaviors: `renderBalanceSummary()`, `renderCharts()`, `renderTrainingProgress()`, `renderJobStatus()`, `initializeDashboard()`
- [x] Add trading/analysis controls and simulated trade overlays.
  - Files: `frontend/trading_panel.js`, `frontend/settings_panel.js`
  - Functions/behaviors: `showActiveTrades()`, `drawSimulatedTrades()`, `initializeTradingPanel()`
- [x] Provide settings interface for API keys, pair restrictions, housekeeping.
  - Files: `frontend/settings_panel.js`, `frontend/settings.css`
  - Functions: `renderSettingsForm()`, `buildPairsList()`, `persistSettings()`, `initializeSettingsPanel()`
- [x] Surface job/background status and available markets on the dashboard.
  - Files: `frontend/dashboard.js`, `frontend/styles.css`
  - Behaviors: `analytics_summary`, `background_jobs section`, `available_pairs count`

## Stage 4: Infrastructure & Testing
- [ ] Containerize the application for training + execution.
  - Files: `Dockerfile`, `docker-compose.yml`, `scripts/run_training.sh`, `scripts/run_execution.sh`
  - Functions/Scripts: `build_image()`, `start_training_worker()`, `start_execution_worker()`
- [ ] Enable docker-compose workflow with persistent data volume.
  - Files: `Dockerfile`, `docker-compose.yml`, `README.md`
  - Behaviors: `docker compose up --build`, `data volume at /app/data`, `env credentials pass-through`
- [ ] Add unit tests and E2E flows.
  - Files: `tests/unit/backend/test_*`, `tests/e2e/test_dashboard_flow.py`
  - Focus: training data collection, execution safeguards, dashboard render, mode switching.
- [ ] Add documentation for running/troubleshooting.
  - Files: `README.md`, `docs/usage.md`
  - Content: setup steps, training vs execution guidelines, data retention policies
- [ ] Provide orchestrators and API surface for frontend integrations.
  - Files: `backend/service.py`, `backend/server.py`, `scripts/run_training.sh`, `scripts/run_execution.sh`, `scripts/run_server.sh`
  - Functions: `run_training_session()`, `run_execution_session()`, `run_server()`
  - Behaviors: `API status polling`, `audit log delivery`
- [ ] Verify container rebuild/logs and commit.
  - Steps: `docker compose up --build`, `docker compose logs --tail 20`, `docker compose down`
  - Notes: commit changes with descriptive message to capture what was done.
