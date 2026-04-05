"""Lightweight status API server for the dashboard."""

import ast
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

from backend.api_client import get_exchange_client
from backend.audit import fetch_recent_actions, log_action
from backend.config import load_settings
from backend.db_trading import get_trading_connection
from backend.db_system import get_system_connection
from backend.migrations import run_migrations


def _json_response(handler: BaseHTTPRequestHandler, data: Dict[str, Any], status: int = 200) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(json.dumps(data).encode())


def get_status_payload() -> Dict[str, Any]:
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
    try:
        client = get_exchange_client(
            "nestex",
            {"api_key": config.api_key, "api_secret": config.api_secret},
        )
        balances = client.fetch_balances()
    except Exception as exc:  # pragma: no cover - network stub
        balances = {"error": str(exc)}

    payload: Dict[str, Any] = {
        "mode": config.mode,
        "balances": balances,
        "snapshots": snapshots,
        "analytics": analytics,
        "risk_events": risk_events,
        "recent_actions": fetch_recent_actions(20),
        "session": dict(last_session) if last_session else {},
    }
    return payload


STATIC_DIR = Path(__file__).resolve().parent.parent / "frontend"


def _guess_content_type(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


class TradingStatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/api/status":
            self.send_error(404, "Not found")
            return
        payload = get_status_payload()
        _json_response(self, payload)

    def do_HEAD(self) -> None:
        if self.path.startswith("/api/status"):
            self.send_response(200)
            self.end_headers()
        else:
            self.send_static_file()

    def do_GET(self) -> None:
        if self.path.startswith("/api/status"):
            payload = get_status_payload()
            _json_response(self, payload)
        else:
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
