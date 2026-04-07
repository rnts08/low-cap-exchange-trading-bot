"""Performance metrics tracking for execution time and latency."""

import time
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from threading import Lock


@dataclass
class PerformanceMetric:
    name: str
    start_time: float
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def stop(self) -> float:
        self.end_time = time.time()
        self.duration_ms = (self.end_time - self.start_time) * 1000
        return self.duration_ms


class PerformanceTracker:
    _instance = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._metrics = []
                    cls._instance._current = None
        return cls._instance

    def start(
        self, name: str, metadata: Optional[Dict[str, Any]] = None
    ) -> PerformanceMetric:
        metric = PerformanceMetric(
            name=name,
            start_time=time.time(),
            metadata=metadata or {},
        )
        self._current = metric
        return metric

    def stop(self, metadata: Optional[Dict[str, Any]] = None) -> Optional[float]:
        if self._current is None:
            return None
        if metadata:
            self._current.metadata.update(metadata)
        duration = self._current.stop()
        self._metrics.append(self._current)
        self._current = None
        return duration

    def get_metrics(self, name: Optional[str] = None, limit: int = 100) -> list:
        metrics = self._metrics
        if name:
            metrics = [m for m in metrics if m.name == name]
        return metrics[-limit:]

    def get_average_duration(self, name: str) -> float:
        relevant = [
            m for m in self._metrics if m.name == name and m.duration_ms is not None
        ]
        if not relevant:
            return 0.0
        return sum(m.duration_ms for m in relevant) / len(relevant)

    def clear(self) -> None:
        self._metrics.clear()
        self._current = None

    def summary(self) -> Dict[str, Any]:
        by_name: Dict[str, list] = {}
        for m in self._metrics:
            if m.duration_ms is not None:
                by_name.setdefault(m.name, []).append(m.duration_ms)
        result = {}
        for name, durations in by_name.items():
            result[name] = {
                "count": len(durations),
                "avg_ms": sum(durations) / len(durations),
                "min_ms": min(durations),
                "max_ms": max(durations),
            }
        return result


def track_performance(name: str, metadata: Optional[Dict[str, Any]] = None):
    """Decorator/context manager for tracking performance."""
    tracker = PerformanceTracker()

    class PerformanceContext:
        def __enter__(self):
            tracker.start(name, metadata)
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            tracker.stop({"error": str(exc_val) if exc_type else None})
            return False

    return PerformanceContext()
