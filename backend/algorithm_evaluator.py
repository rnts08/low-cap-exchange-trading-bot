"""Evaluator that keeps track of per-pair algorithm performance."""

import time
from typing import Callable, Dict, Any

from backend.audit import log_action
from backend.training import record_training_metric


class AlgorithmEvaluator:
    SIGNAL_WEIGHT = 2.0
    METRIC_WEIGHT = 1.0

    def __init__(
        self,
        metric_recorder: Callable[[str, str, float], None] | None = None,
        logger: Callable[[str, Dict[str, Any] | None], None] | None = None,
    ) -> None:
        self._best: Dict[str, Dict[str, Any]] = {}
        self.metric_recorder = metric_recorder or record_training_metric
        self.logger = logger or log_action

    def evaluate(self, pair: str, algorithm: str, result: Dict[str, Any]) -> float:
        score = self._score(result)
        metric_name = f"algo_{algorithm}_score"
        self.metric_recorder(pair, metric_name, score)
        current = self._best.get(pair)
        if current is None or score > current["score"]:
            self._best[pair] = {
                "algorithm": algorithm,
                "score": score,
                "updated": time.time(),
            }
            self.logger(
                "algorithm_best_updated",
                {"pair": pair, "algorithm": algorithm, "score": score},
            )
        return score

    def best_summary(self) -> Dict[str, Dict[str, Any]]:
        return {
            pair: {"algorithm": info["algorithm"], "score": info["score"]}
            for pair, info in self._best.items()
        }

    @staticmethod
    def _score(result: Dict[str, Any]) -> float:
        if not result:
            return 0.0
        signal_score = 0.0
        signal_count = 0
        metric_score = 0.0
        metric_count = 0

        signal_keywords = {
            "buy",
            "sell",
            "hold",
            "long",
            "short",
            "signal",
            "action",
            "direction",
            "decision",
        }
        for key, value in result.items():
            key_lower = str(key).lower()
            if key_lower in signal_keywords or any(
                kw in key_lower for kw in signal_keywords
            ):
                if isinstance(value, str):
                    value_lower = value.lower()
                    if value_lower in {"buy", "long", "bullish", "up"}:
                        signal_score += 1.0
                    elif value_lower in {"sell", "short", "bearish", "down"}:
                        signal_score += 1.0
                    elif value_lower in {"hold", "neutral", "wait"}:
                        signal_score += 0.5
                    signal_count += 1
                elif isinstance(value, (int, float)):
                    signal_score += abs(value) * 0.1
                    signal_count += 1
            elif isinstance(value, (int, float)):
                metric_score += abs(value)
                metric_count += 1
            elif isinstance(value, str):
                try:
                    metric_score += abs(float(value))
                    metric_count += 1
                except ValueError:
                    continue

        weighted = 0.0
        if signal_count > 0:
            weighted += (signal_score / signal_count) * AlgorithmEvaluator.SIGNAL_WEIGHT
        if metric_count > 0:
            weighted += (metric_score / metric_count) * AlgorithmEvaluator.METRIC_WEIGHT

        total_weight = (
            AlgorithmEvaluator.SIGNAL_WEIGHT + AlgorithmEvaluator.METRIC_WEIGHT
        )
        return weighted / 2.0 if total_weight > 0 else 0.0
