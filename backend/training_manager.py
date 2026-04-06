"""Background manager that keeps training running when credentials exist."""

import threading
import time
from typing import Iterable, Optional, Dict, List, Any, Tuple

from backend.algorithms.registry import get_algorithms, Algorithm
from backend.algorithm_evaluator import AlgorithmEvaluator
from backend.audit import log_action
from backend.config import load_settings
from backend.data_collector import collect_tick
from backend.exchange_manager import ExchangeManager
from backend.retention import purge_old_snapshots
from backend.session_manager import create_session_context, snapshot_session_state
from backend.training import compare_to_historical, compute_fee_slippage, simulate_ghost_trades


class TrainingManager:
    def __init__(self, exchange_name: str = "nestex") -> None:
        self._exchange_name = exchange_name
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._state: str = "stopped"
        self._session_id: Optional[int] = None
        self._last_error: str = ""
        self._last_cycle: float = 0.0
        self._credentials: Dict[str, str] = {}
        self._insights: List[Dict[str, Any]] = []
        self._insight_history: List[Dict[str, Any]] = []
        self._pair_summary: Dict[str, Dict[str, Any]] = {}
        self._exchange_summary: Dict[str, Dict[str, Any]] = {}
        self._algorithms: List[Algorithm] = get_algorithms()
        self._context_pairs: Dict[str, Tuple[str, ...]] = {}
        self._last_cycle_summary: Dict[str, Any] = {}
        self._last_retention_run: float = 0.0
        self._evaluator = AlgorithmEvaluator()

    def start(self) -> None:
        if not self._thread.is_alive():
            self._state = "initializing"
            self._thread.start()

    def pause(self) -> None:
        if not self._pause_event.is_set():
            self._pause_event.set()
            self._state = "paused"
            log_action("training_paused", {})

    def resume(self) -> None:
        if self._pause_event.is_set():
            self._pause_event.clear()
            self._state = "running"
            log_action("training_resumed", {})

    def stop(self) -> None:
        self._stop_event.set()
        self._thread.join(timeout=2)
        self._state = "stopped"

    def status_snapshot(self) -> dict[str, object]:
        return {
            "state": "paused" if self._pause_event.is_set() else self._state,
            "paused": self._pause_event.is_set(),
            "last_cycle": self._last_cycle,
            "last_error": self._last_error,
            "session_id": self._session_id,
            "pairs": self._context_pairs,
            "insights": self._insights,
            "algorithm_scores": self._evaluator.best_summary(),
            "pair_summary": self._pair_summary,
            "insight_history": list(self._insight_history),
            "exchange_summary": self._exchange_summary,
            "cycle_summary": self._last_cycle_summary,
        }

    def _run(self) -> None:
        while not self._stop_event.is_set():
            config = load_settings()
            if not any(creds.get("api_key") for creds in config.exchange_credentials.values()):
                self._state = "waiting_credentials"
                self._session_id = None
                self._context_pairs = {}
                self._credentials = {}
                time.sleep(2)
                continue
            manager = ExchangeManager(config)
            contexts = list(manager.contexts())
            if not contexts:
                self._state = "waiting_credentials"
                time.sleep(2)
                continue
            if config.mode != "training":
                self._state = "idle"
                self._session_id = None
                time.sleep(1)
                continue
            if self._pause_event.is_set():
                self._state = "paused"
                time.sleep(1)
                continue
            self._state = "running"
            cycle_started = time.time()
            self._exchange_summary = {}
            try:
                self._ensure_session(contexts)
                self._context_pairs = {ctx.name: ctx.pairs for ctx in contexts}
                total_pairs = 0
                processed_pairs = 0
                failed_pairs = 0
                per_exchange: Dict[str, Dict[str, int]] = {}
                for ctx in contexts:
                    trades = ctx.client.fetch_trades() or []
                    self._record_exchange_summary(ctx.name, ctx.pairs, len(trades), cycle_started)
                    bucket = per_exchange.setdefault(ctx.name, {"pairs": 0, "processed": 0, "failed": 0})
                    for pair in ctx.pairs:
                        total_pairs += 1
                        bucket["pairs"] += 1
                        try:
                            snapshot = collect_tick(ctx.client, pair)
                            ghost = simulate_ghost_trades(snapshot)
                            compute_fee_slippage([ghost])
                            list(compare_to_historical(pair, threshold=0.02))
                            self._apply_algorithms(ctx.name, pair, snapshot, trades)
                            processed_pairs += 1
                            bucket["processed"] += 1
                        except Exception as exc:
                            self._last_error = str(exc)
                            failed_pairs += 1
                            bucket["failed"] += 1
                            log_action(
                                "training_pair_error",
                                {"exchange": ctx.name, "pair": pair, "error": self._last_error},
                            )
                            continue
                if failed_pairs == 0:
                    self._last_error = ""
                self._last_cycle_summary = {
                    "total_pairs": total_pairs,
                    "processed_pairs": processed_pairs,
                    "failed_pairs": failed_pairs,
                    "exchanges": per_exchange,
                    "timestamp": cycle_started,
                }
                log_action("training_cycle_summary", self._last_cycle_summary)
                self._last_cycle = time.time()
                if self._session_id:
                    snapshot_session_state(
                        self._session_id,
                        {"last_cycle": self._last_cycle, "cycle_summary": self._last_cycle_summary},
                    )
                self._run_retention(config.retention_days, cycle_started)
                time.sleep(config.training_interval)
            except Exception as exc:
                self._last_error = str(exc)
                log_action("training_cycle_error", {"error": self._last_error})
                time.sleep(5)

    def _ensure_session(self, contexts: List[Any]) -> None:
        if self._session_id:
            return
        metadata = {
            "status": "running",
            "pairs": {ctx.name: list(ctx.pairs) for ctx in contexts},
            "algorithms": [algorithm.name for algorithm in self._algorithms],
        }
        self._session_id = create_session_context("training", metadata)
        log_action("training_session_started", metadata)

    def _run_retention(self, retention_days: int, cycle_started: float) -> None:
        if retention_days <= 0:
            return
        # Avoid aggressive delete loops while still enforcing retention regularly.
        if self._last_retention_run and (cycle_started - self._last_retention_run) < 300:
            return
        purge_old_snapshots(retention_days)
        self._last_retention_run = cycle_started

    def _apply_algorithms(
        self, exchange: str, pair: str, snapshot: Dict[str, Any], trades: Iterable[Dict[str, Any]]
    ) -> None:
        context = {"exchange": exchange, "pair": pair, "snapshot": snapshot, "trades": trades}
        for algorithm in self._algorithms:
            result = algorithm.analyze(context)
            if not result:
                continue
            score = self._evaluator.evaluate(pair, algorithm.name, result)
            insight = {
                "exchange": exchange,
                "pair": pair,
                "algorithm": algorithm.name,
                "result": {**result, "score": score},
                "timestamp": time.time(),
            }
            self._record_insight(insight)
            self._update_pair_summary(exchange, pair, algorithm.name, score, insight["timestamp"], result)

    def _record_exchange_summary(self, name: str, pairs: Tuple[str, ...], trade_count: int, timestamp: float) -> None:
        self._exchange_summary[name] = {
            "pairs_tracked": len(pairs or ()),
            "last_cycle": timestamp,
            "trades_collected": trade_count,
        }

    def _record_insight(self, insight: Dict[str, Any]) -> None:
        self._insights.append(insight)
        if len(self._insights) > 16:
            self._insights = self._insights[-16:]
        self._insight_history.append(insight)
        if len(self._insight_history) > 64:
            self._insight_history = self._insight_history[-64:]

    def _update_pair_summary(
        self,
        exchange: str,
        pair: str,
        algorithm: str,
        score: float,
        timestamp: float,
        result: Dict[str, Any],
    ) -> None:
        current = self._pair_summary.get(pair)
        payload = {
            "exchange": exchange,
            "algorithm": algorithm,
            "score": score,
            "timestamp": timestamp,
            "result": result,
        }
        if current is None or score >= current.get("score", 0):
            self._pair_summary[pair] = payload
