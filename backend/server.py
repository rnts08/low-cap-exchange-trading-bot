"""Lightweight status API server for the dashboard."""

import ast
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

from backend.api_client import get_exchange_client
from backend.audit import fetch_recent_actions, log_action
from backend.config import load_settings, persist_settings
from backend.db_trading import get_trading_connection
from backend.db_system import get_system_connection
from backend.migrations import run_migrations
from backend.session_manager import track_mode_history

STATIC_DIR = Path(__file__).resolve().parent.parent / "frontend"


def _json_response(handler: BaseHTTPRequestHandler, data: Dict[str, Any], status: int = 200) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(json.dumps(data).encode())


def _build_analytics_summary() -> Dict[str, Any]:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT metric, AVG(value) as avg_value FROM analytics GROUP BY metric")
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


def _response_payload() -> Dict[str, Any]:
    conn = get_trading_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT pair, data, timestamp FROM snapshots ORDER BY timestamp DESC LIMIT 5")
    snapshots = [
        {"pair": row["pair"], "data": ast.literal_eval(row["data"]), "timestamp": row["timestamp"]}
        for row in cursor.fetchall()
    ]
    cursor.execute("SELECT pair, metric, value, recorded FROM analytics ORDER BY recorded DESC LIMIT 10")
    analytics = [dict(row) for row in cursor.fetchall()]
    cursor.execute("SELECT context, severity, detail, recorded FROM risk_events ORDER BY recorded DESC LIMIT 5")
    risk_events = [dict(row) for row in cursor.fetchall()]
    conn.close()
    sys_conn = get_system_connection()
    sys_cursor = sys_conn.cursor()
    sys_cursor.execute("SELECT mode, metadata, started FROM sessions ORDER BY started DESC LIMIT 1")
    last_session = sys_cursor.fetchone()
    sys_conn.close()
    config = load_settings()
    client = None
    available_pairs: List[str] = []
    balances = {}
    if config.api_key and config.api_secret:
        try:
            client = get_exchange_client(
                "nestex",
                {"api_key": config.api_key, "api_secret": config.api_secret},
            )
            balances = client.fetch_balances()
            available_pairs = [ticker["pair"] for ticker in client.fetch_tickers() if ticker.get("pair")]
        except Exception as exc:
            balances = {"error": str(exc)}
    payload = {
        "mode": config.mode,
        "balances": balances,
        "snapshots": snapshots,
        "analytics": analytics,
        "risk_events": risk_events,
        "recent_actions": fetch_recent_actions(20),
        "session": dict(last_session) if last_session else {},
        "background_jobs": _collect_job_statuses(),
        "analytics_summary": _build_analytics_summary(),
        "available_pairs": available_pairs,
        "settings": {
            "api_key": config.api_key,
            "enabled_pairs": config.enabled_pairs,
        },
        "recent_sessions": list(track_mode_history())[:5],
    }
    return payload


def _guess_content_type(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


class TradingStatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            payload = _response_payload()
            _json_response(self, payload)
            return
        if self.path == "/api/tickers":
            self.handle_tickers()
            return
        self.send_static_file()

    def do_POST(self) -> None:
        if self.path == "/api/settings":
            self.handle_settings_post()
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
        if not config.api_key or not config.api_secret:
            _json_response(self, {"success": False, "message": "Credentials required"}, status=400)
            return
        try:
            client = get_exchange_client(
                "nestex",
                {"api_key": config.api_key, "api_secret": config.api_secret},
            )
            tickers = client.fetch_tickers()
            pairs = [ticker["pair"] for ticker in tickers if ticker.get("pair")]
            _json_response(self, {"success": True, "tickers": tickers, "pairs": pairs})
        except Exception as exc:
            _json_response(self, {"success": False, "error": str(exc)}, status=500)

    def handle_settings_post(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode()
        payload = json.loads(body or "{}")
        config = load_settings()
        updated = {}
        if "api_key" in payload:
            config.api_key = payload["api_key"]
            updated["api_key"] = True
        if "api_secret" in payload:
            config.api_secret = payload["api_secret"]
            updated["api_secret"] = True
        if "enabled_pairs" in payload:
            config.enabled_pairs = tuple(payload["enabled_pairs"])
            updated["enabled_pairs"] = len(config.enabled_pairs)
        persist_settings(config)
        log_action("settings_update", {"updated": updated})
        available_pairs = []
        if config.api_key and config.api_secret:
            try:
                client = get_exchange_client(
                    "nestex",
                    {"api_key": config.api_key, "api_secret": config.api_secret},
                )
                available_pairs = [ticker["pair"] for ticker in client.fetch_tickers() if ticker.get("pair")]
            except Exception:
                available_pairs = []
        _json_response(self, {"success": True, "available_pairs": available_pairs})


def run_server(port: int = 8000) -> None:
    run_migrations()
    server = HTTPServer(("0.0.0.0", port), TradingStatusHandler)
    log_action("start_server", {"port": port})
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log_action("stop_server", {"port": port})
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
