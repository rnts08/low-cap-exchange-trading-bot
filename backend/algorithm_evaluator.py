"""Evaluator that keeps track of per-pair algorithm performance."""

import time
from typing import Callable, Dict, Any

from backend.audit import log_action
from backend.training import record_training_metric


class AlgorithmEvaluator:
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
            self._best[pair] = {"algorithm": algorithm, "score": score, "updated": time.time()}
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
        values = []
        for value in result.values():
            if isinstance(value, (int, float)):
                values.append(abs(value))
            elif isinstance(value, str):
                try:
                    values.append(abs(float(value)))
                except ValueError:
                    continue
        if not values:
            return 0.0
        return sum(values) / len(values)
