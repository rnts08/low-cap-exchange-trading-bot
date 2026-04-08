"""Lightweight status API server for the dashboard."""

import ast
import json
import mimetypes
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List
from urllib.parse import parse_qs, urlparse

from backend.api_client import available_exchanges, normalize_exchange_name
from backend.exchanges import cexius, nestex  # noqa: F401 to register exchange clients
from backend.audit import fetch_recent_actions, log_action
from backend.config import load_settings, persist_settings
from backend.db_trading import get_trading_connection, get_order_history
from backend.db_system import get_system_connection
from backend.migrations import run_migrations
from backend.session_manager import track_mode_history
from backend.exchange_manager import ExchangeManager
from backend.training_manager import TrainingManager
from backend.pair_utils import normalize_pair
from backend.metrics import PerformanceTracker

STATIC_DIR = Path(__file__).resolve().parent.parent / "frontend"
TRAINING_MANAGER = TrainingManager()
_EXCHANGE_CACHE: Dict[str, Any] = {
    "timestamp": 0.0,
    "signature": "",
    "balances": {},
    "available_pairs": [],
    "recent_trades": [],
    "orderbooks": {},
    "tradebooks": {},
}
_EXCHANGE_CACHE_TTL_SECONDS = 12.0
_EXCHANGE_CACHE_LOCK = threading.Lock()
_EXCHANGE_CACHE_REFRESHING = False


def _json_response(
    handler: BaseHTTPRequestHandler, data: Dict[str, Any], status: int = 200
) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(json.dumps(data).encode())


def _is_truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _build_analytics_summary() -> Dict[str, Any]:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT metric, AVG(value) as avg_value FROM analytics GROUP BY metric"
    )
    rows = cursor.fetchall()
    conn.close()
    return {row["metric"]: float(row["avg_value"]) for row in rows}


def _collect_job_statuses() -> List[Dict[str, Any]]:
    conn = get_system_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT mode, metadata, started FROM sessions ORDER BY started DESC LIMIT 5"
    )
    rows = cursor.fetchall()
    conn.close()
    statuses: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        mode = row["mode"]
        if mode in seen:
            continue
        seen.add(mode)
        metadata = {}
        if row["metadata"]:
            try:
                metadata = json.loads(row["metadata"])
            except json.JSONDecodeError:
                metadata = {}
        statuses.append(
            {
                "mode": mode,
                "started": row["started"],
                "metadata": metadata,
            }
        )
    return statuses


def _build_enabled_pair_map(
    raw_pairs: List[str],
    selected_exchanges: Iterable[str],
    available_ids: set[str],
) -> Dict[str, List[str]]:
    """Normalize the user-selected pairs for each exchange."""
    pairs_map: Dict[str, List[str]] = {}
    for token in raw_pairs or []:
        if not isinstance(token, str) or ":" not in token:
            continue
        raw_exchange, raw_pair = token.split(":", 1)
        exchange = normalize_exchange_name(raw_exchange)
        pair = normalize_pair(raw_pair)
        if not exchange or not pair or exchange not in available_ids:
            continue
        bucket = pairs_map.setdefault(exchange, [])
        if pair not in bucket:
            bucket.append(pair)
    target_exchanges = {
        entry for entry in (selected_exchanges or ()) if entry in available_ids
    }
    target_exchanges.update(pairs_map.keys())
    for exchange in target_exchanges:
        pairs_map.setdefault(exchange, [])
    return pairs_map


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _response_payload() -> Dict[str, Any]:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT pair, data, timestamp FROM snapshots ORDER BY timestamp DESC LIMIT 5"
    )
    snapshots = [
        {
            "pair": row["pair"],
            "data": ast.literal_eval(row["data"]),
            "timestamp": row["timestamp"],
        }
        for row in cursor.fetchall()
    ]
    cursor.execute(
        "SELECT pair, metric, value, recorded FROM analytics ORDER BY recorded DESC LIMIT 10"
    )
    analytics = [dict(row) for row in cursor.fetchall()]
    cursor.execute(
        "SELECT context, severity, detail, recorded FROM risk_events ORDER BY recorded DESC LIMIT 5"
    )
    risk_events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    sys_conn = get_system_connection()
    sys_cursor = sys_conn.cursor()
    sys_cursor.execute(
        "SELECT mode, metadata, started FROM sessions ORDER BY started DESC LIMIT 1"
    )
    last_session = sys_cursor.fetchone()
    sys_conn.close()
    config = load_settings()
    exchange_snapshot = _exchange_snapshot(config)
    balance_summary = exchange_snapshot["balances"]
    available_pairs = exchange_snapshot["available_pairs"]
    recent_trades = exchange_snapshot["recent_trades"]
    payload = {
        "mode": config.mode,
        "balances": balance_summary,
        "snapshots": snapshots,
        "analytics": analytics,
        "risk_events": risk_events,
        "recent_actions": fetch_recent_actions(20),
        "session": dict(last_session) if last_session else {},
        "background_jobs": _collect_job_statuses(),
        "analytics_summary": _build_analytics_summary(),
        "available_pairs": available_pairs,
        "recent_trades": recent_trades,
        "settings": {
            "exchange_credentials": config.exchange_credentials,
            "enabled_exchanges": list(config.enabled_exchanges),
            "enabled_pairs": {
                name: list(pairs) for name, pairs in config.enabled_pairs.items()
            },
            "algorithm_params": config.algorithm_params,
            "supported_exchanges": [asdict(entry) for entry in available_exchanges()],
            "budget_per_pair": config.budget_per_pair,
            "max_drawdown": config.max_drawdown,
            "retention_days": config.retention_days,
            "training_interval": config.training_interval,
            "execution_interval": config.execution_interval,
            "circuit_breaker_seconds": config.circuit_breaker_seconds,
            "stale_data_seconds": config.stale_data_seconds,
            "live_trading_enabled": config.live_trading_enabled,
        },
        "recent_sessions": list(track_mode_history())[:5],
        "training": TRAINING_MANAGER.status_snapshot(),
        "performance": PerformanceTracker().summary(),
        "orders": get_order_history(20),
    }
    return payload


def _fetch_market_data(exchange: str, pair: str) -> Dict[str, Any]:
    config = load_settings()
    manager = ExchangeManager(config)
    orderbook = manager.fetch_orderbook(exchange, pair)
    tradebook = manager.fetch_tradebook(exchange, pair, limit=30)
    return {
        "orderbook": orderbook,
        "tradebook": tradebook,
    }


def _exchange_snapshot(config) -> Dict[str, Any]:
    _schedule_exchange_cache_refresh(config)
    with _EXCHANGE_CACHE_LOCK:
        return {
            "balances": dict(_EXCHANGE_CACHE.get("balances", {})),
            "available_pairs": list(_EXCHANGE_CACHE.get("available_pairs", [])),
            "recent_trades": list(_EXCHANGE_CACHE.get("recent_trades", [])),
            "orderbooks": dict(_EXCHANGE_CACHE.get("orderbooks", {})),
            "tradebooks": dict(_EXCHANGE_CACHE.get("tradebooks", {})),
        }


def _schedule_exchange_cache_refresh(config) -> None:
    global _EXCHANGE_CACHE_REFRESHING
    now = time.time()
    signature = _exchange_cache_signature(config)
    with _EXCHANGE_CACHE_LOCK:
        if _EXCHANGE_CACHE_REFRESHING:
            return
        cached_signature = str(_EXCHANGE_CACHE.get("signature", ""))
        if (
            cached_signature == signature
            and now - float(_EXCHANGE_CACHE.get("timestamp", 0.0))
            <= _EXCHANGE_CACHE_TTL_SECONDS
        ):
            return
        _EXCHANGE_CACHE_REFRESHING = True
    worker = threading.Thread(
        target=_refresh_exchange_cache, args=(config, signature), daemon=True
    )
    worker.start()


def _refresh_exchange_cache(config, signature: str) -> None:
    global _EXCHANGE_CACHE_REFRESHING
    try:
        manager = ExchangeManager(config)
        with _EXCHANGE_CACHE_LOCK:
            cached_balances = _EXCHANGE_CACHE.get("balances", {})
            cached_pairs = _EXCHANGE_CACHE.get("available_pairs", [])
            cached_trades = _EXCHANGE_CACHE.get("recent_trades", [])
        try:
            balances = manager.balance_summary()
        except Exception as exc:  # pragma: no cover
            log_action("exchange_balance_summary_failure", {"error": str(exc)})
            balances = cached_balances
        try:
            available_pairs = manager.available_pairs()
        except Exception as exc:  # pragma: no cover
            log_action("exchange_available_pairs_failure", {"error": str(exc)})
            available_pairs = cached_pairs
        try:
            recent_trades = manager.recent_trades(limit_per_exchange=12)
        except Exception as exc:  # pragma: no cover
            log_action("exchange_recent_trades_failure", {"error": str(exc)})
            recent_trades = cached_trades
        with _EXCHANGE_CACHE_LOCK:
            _EXCHANGE_CACHE.update(
                {
                    "timestamp": time.time(),
                    "signature": signature,
                    "balances": balances,
                    "available_pairs": available_pairs,
                    "recent_trades": recent_trades,
                }
            )
    finally:
        with _EXCHANGE_CACHE_LOCK:
            _EXCHANGE_CACHE_REFRESHING = False


def _exchange_cache_signature(config) -> str:
    summary = {
        "manager": id(ExchangeManager),
        "enabled_exchanges": list(config.enabled_exchanges),
        "enabled_pairs": {
            name: list(pairs) for name, pairs in sorted(config.enabled_pairs.items())
        },
        "credentials": {
            name: bool((creds or {}).get("api_key") or (creds or {}).get("api_secret"))
            for name, creds in sorted(config.exchange_credentials.items())
        },
    }
    return json.dumps(summary, sort_keys=True)


def _guess_content_type(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


class TradingStatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            payload = _response_payload()
            _json_response(self, payload)
            return
        if self.path.startswith("/api/training"):
            self.handle_training_status()
            return
        if self.path.startswith("/ws/prices"):
            self.handle_price_stream()
            return
        if self.path == "/api/tickers":
            self.handle_tickers()
            return
        if self.path.startswith("/api/market"):
            self.handle_market_data()
            return
        self.send_static_file()

    def handle_market_data(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        exchange = (params.get("exchange") or [""])[0]
        pair = (params.get("pair") or [""])[0]
        if not exchange or not pair:
            _json_response(
                self,
                {"success": False, "error": "exchange and pair required"},
                status=400,
            )
            return
        data = _fetch_market_data(exchange, pair)
        _json_response(self, {"success": True, **data})

    def do_POST(self) -> None:
        if self.path == "/api/settings":
            self.handle_settings_post()
            return
        if self.path == "/api/training":
            self.handle_training_action()
            return
        self.send_error(404, "Not found")

    def do_HEAD(self) -> None:
        if self.path.startswith("/api/status") or self.path == "/api/tickers":
            self.send_response(200)
            self.end_headers()
            return
        self.send_static_file()

    def send_static_file(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", ""):
            target = STATIC_DIR / "index.html"
        else:
            relative = path.lstrip("/")
            target = STATIC_DIR / relative
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            self.send_error(404, "Not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", _guess_content_type(target.name))
        self.end_headers()
        with open(target, "rb") as fh:
            self.wfile.write(fh.read())

    def handle_tickers(self) -> None:
        config = load_settings()
        manager = ExchangeManager(config)
        pairs = manager.available_pairs()
        if not pairs:
            _json_response(
                self,
                {"success": False, "message": "No exchange credentials configured"},
                status=400,
            )
            return
        _json_response(self, {"success": True, "available_pairs": pairs})

    def handle_price_stream(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        accept_header = self.headers.get("Accept", "")
        wants_stream = (
            _is_truthy((params.get("stream") or [""])[0])
            or "text/event-stream" in accept_header
        )
        if not wants_stream:
            _json_response(
                self,
                {
                    "success": True,
                    "streaming": False,
                    "message": "SSE available via /ws/prices?stream=1",
                },
            )
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        started = time.time()
        while time.time() - started < 60:
            try:
                payload = _response_payload()
                frame = f"event: status\ndata: {json.dumps(payload)}\n\n"
                self.wfile.write(frame.encode())
                self.wfile.flush()
                time.sleep(2.5)
            except (BrokenPipeError, ConnectionResetError):
                break

    def handle_settings_post(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode()
        payload = json.loads(body or "{}")
        config = load_settings()
        updated = {}
        descriptors = available_exchanges()
        available_ids = {entry.id for entry in descriptors}
        if "exchange" in payload and isinstance(payload["exchange"], str):
            exchange = normalize_exchange_name(payload["exchange"])
            if not exchange or exchange not in available_ids:
                exchange = None
        else:
            exchange = None
        if exchange:
            creds = dict(config.exchange_credentials.get(exchange, {}))
            if "api_key" in payload:
                creds["api_key"] = payload["api_key"]
                updated[f"{exchange}_api_key"] = True
            if "api_secret" in payload:
                creds["api_secret"] = payload["api_secret"]
                updated[f"{exchange}_api_secret"] = True
            if creds:
                config.exchange_credentials[exchange] = creds
        selected_exchanges = tuple(config.enabled_exchanges)
        if "enabled_exchanges" in payload and isinstance(
            payload["enabled_exchanges"], list
        ):
            ext: List[str] = []
            for raw_name in payload["enabled_exchanges"]:
                normalized = (
                    normalize_exchange_name(raw_name)
                    if isinstance(raw_name, str)
                    else None
                )
                if normalized and normalized in available_ids:
                    ext.append(normalized)
            config.enabled_exchanges = tuple(ext)
            selected_exchanges = tuple(ext)
            updated["enabled_exchanges"] = len(ext)
        if "enabled_pairs" in payload and isinstance(payload["enabled_pairs"], list):
            pairs_map = _build_enabled_pair_map(
                payload["enabled_pairs"], selected_exchanges, available_ids
            )
            merged = {**config.enabled_pairs}
            for exchange_id in selected_exchanges:
                merged[exchange_id] = ()
            for exchange, pair_list in pairs_map.items():
                merged[exchange] = tuple(pair_list)
            config.enabled_pairs = merged
            updated["enabled_pairs"] = sum(len(v) for v in pairs_map.values())
        if "mode" in payload and payload["mode"] in ("training", "execution"):
            config.mode = payload["mode"]
            updated["mode"] = config.mode
        if "live_trading_enabled" in payload and isinstance(
            payload["live_trading_enabled"], bool
        ):
            config.live_trading_enabled = payload["live_trading_enabled"]
            updated["live_trading_enabled"] = config.live_trading_enabled
        numeric_float_fields = {
            "budget_per_pair": (0.0, None),
            "max_drawdown": (0.0, None),
            "training_interval": (0.1, None),
            "execution_interval": (0.1, None),
        }
        for key, (minimum, maximum) in numeric_float_fields.items():
            if key not in payload:
                continue
            parsed = _as_float(payload.get(key))
            if parsed is None:
                continue
            if parsed < minimum:
                continue
            if maximum is not None and parsed > maximum:
                continue
            setattr(config, key, parsed)
            updated[key] = parsed
        numeric_int_fields = {
            "retention_days": (1, None),
            "circuit_breaker_seconds": (1, None),
            "stale_data_seconds": (1, None),
        }
        for key, (minimum, maximum) in numeric_int_fields.items():
            if key not in payload:
                continue
            parsed = _as_int(payload.get(key))
            if parsed is None:
                continue
            if parsed < minimum:
                continue
            if maximum is not None and parsed > maximum:
                continue
            setattr(config, key, parsed)
            updated[key] = parsed
        if "algorithm_params" in payload and isinstance(
            payload["algorithm_params"], dict
        ):
            config.algorithm_params = payload["algorithm_params"]
            updated["algorithm_params"] = config.algorithm_params
        persist_settings(config)
        with _EXCHANGE_CACHE_LOCK:
            _EXCHANGE_CACHE["timestamp"] = 0.0
            _EXCHANGE_CACHE["signature"] = ""
        log_action("settings_update", {"updated": updated})
        manager = ExchangeManager(config)
        try:
            refreshed_pairs = manager.available_pairs()
        except Exception as exc:  # pragma: no cover
            log_action("settings_available_pairs_failure", {"error": str(exc)})
            refreshed_pairs = []
        _json_response(self, {"success": True, "available_pairs": refreshed_pairs})

    def handle_training_status(self) -> None:
        _json_response(
            self, {"success": True, "training": TRAINING_MANAGER.status_snapshot()}
        )

    def handle_training_action(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode()
        payload = json.loads(body or "{}")
        action = payload.get("action")
        if action == "pause":
            TRAINING_MANAGER.pause()
        elif action == "resume":
            TRAINING_MANAGER.resume()
        else:
            _json_response(
                self, {"success": False, "error": "Unknown action"}, status=400
            )
            return
        _json_response(
            self, {"success": True, "training": TRAINING_MANAGER.status_snapshot()}
        )


def run_server(port: int = 8000) -> None:
    run_migrations()
    persist_settings(load_settings())
    TRAINING_MANAGER.start()
    server = ThreadingHTTPServer(("0.0.0.0", port), TradingStatusHandler)
    log_action("start_server", {"port": port})
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log_action("stop_server", {"port": port})
    finally:
        TRAINING_MANAGER.stop()
        server.server_close()


if __name__ == "__main__":
    run_server()
