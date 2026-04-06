import pytest

from backend.algorithm_evaluator import AlgorithmEvaluator


def test_algorithm_evaluator_records_scores():
    recorded: list[tuple[str, str, float]] = []
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda pair, metric, value: recorded.append((pair, metric, value)),
        logger=lambda *args, **kwargs: None,
    )
    score = evaluator.evaluate("BTC/USDT", "market_maker", {"spread": 0.02, "mid": 100})
    assert score == pytest.approx(50.01, rel=1e-2)
    assert recorded
    assert recorded[0][0] == "BTC/USDT"
    assert recorded[0][1] == "algo_market_maker_score"
    summary = evaluator.best_summary()
    assert "BTC/USDT" in summary
    assert summary["BTC/USDT"]["algorithm"] == "market_maker"
    assert summary["BTC/USDT"]["score"] == pytest.approx(score)


def test_algorithm_evaluator_handles_non_numeric_fields():
    evaluator = AlgorithmEvaluator(metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None)
    score = evaluator.evaluate("BTC/USDT", "volume_spike", {"signal": "buy", "volume": "2"})
    assert score == pytest.approx(2.0)
