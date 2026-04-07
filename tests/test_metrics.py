import time
from backend.metrics import PerformanceTracker, PerformanceMetric, track_performance


def test_performance_metric_timing():
    metric = PerformanceMetric(name="test", start_time=time.time())
    assert metric.duration_ms is None
    duration = metric.stop()
    assert duration is not None
    assert duration >= 0


def test_performance_tracker_start_stop():
    tracker = PerformanceTracker()
    tracker.clear()
    tracker.start("op1", {"key": "value"})
    time.sleep(0.01)
    duration = tracker.stop()
    assert duration is not None
    assert duration > 0
    metrics = tracker.get_metrics("op1")
    assert len(metrics) == 1
    assert metrics[0].name == "op1"


def test_performance_tracker_context_manager():
    tracker = PerformanceTracker()
    tracker.clear()
    with track_performance("op2"):
        time.sleep(0.01)
    metrics = tracker.get_metrics("op2")
    assert len(metrics) == 1


def test_performance_tracker_average():
    tracker = PerformanceTracker()
    tracker.clear()
    tracker.start("op3")
    tracker.stop()
    tracker.start("op3")
    tracker.stop()
    avg = tracker.get_average_duration("op3")
    assert avg >= 0


def test_performance_tracker_summary():
    tracker = PerformanceTracker()
    tracker.clear()
    tracker.start("op4")
    tracker.stop()
    tracker.start("op5")
    tracker.stop()
    summary = tracker.summary()
    assert "op4" in summary
    assert "op5" in summary
