# Database Strategy

## Separation of Concerns

- **system.db:** holds configuration (`settings`), auditing (`audit_log`), and session metadata (`sessions`). This database is small and focused on operational control, making it easy to back up, inspect, or rollback user-facing state without touching heavy trading data.
- **trading.db:** stores high-volume trading artifacts: `snapshots`, `trades`, `analytics`, and `risk_events`. Keeping these records isolated allows us to rotate/compress the trading data independently of the system metadata.

## Idempotent Migrations

- Every entrypoint (`backend.service` training/execution loops and `backend.server`) calls `backend.migrations.run_migrations()` before any other database action. `run_migrations()` is responsible for creating tables with `CREATE TABLE IF NOT EXISTS`, so rerunning the stage is safe and can be done before each restart.
- Developers should add new migrations to `backend/db_system.py` or `backend/db_trading.py` and ensure `run_migrations()` references them so the stage stays centralized.

## Credentials & Startup

- Training/execution entrypoints now call `backend.config.require_credentials()` and refuse to proceed until a Nestex API key and secret are stored in `system.db`. This ensures we begin capturing real data and monitoring trades only when the exchange credentials are provided via the settings UI or backend config scripts.
- Settings remain persisted in `system.db`, and the settings module can read/write them as part of the migration stage so that `system.db` always reflects the latest configuration before trading commences.
