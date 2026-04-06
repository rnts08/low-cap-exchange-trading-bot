# Changelog

## Unreleased

- Added `_build_enabled_pair_map()` and normalized settings handling so the UI can persist exchange/pair selections safely while `/ws/prices` now returns the documented stub response.
- Hardened `ExchangeManager` to keep running when hydration or balance enrichment hiccups occur and to surface pair collections that include balances plus registered pairs.
- Extended `TrainingManager.status_snapshot()` with `pair_summary`, `exchange_summary`, and `insight_history` so the frontend can render exchange coverage, pair rankings, and timeline sparklines without extra calls.
- Dashboard.js now renders exchange coverage, pair insight, and insight timeline cards for every algorithm/pair plus the updated layout; README/docs mention the richer visualization layer and new training tests.
- Tests: `python3 -m pytest` (including the new `tests/test_training_manager.py`); Docker workflow stays the same (`docker compose up --build`, inspect logs, `docker compose down`).
