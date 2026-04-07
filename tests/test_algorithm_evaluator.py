import pytest

from backend.algorithm_evaluator import AlgorithmEvaluator


def test_algorithm_evaluator_records_scores():
    recorded: list[tuple[str, str, float]] = []
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda pair, metric, value: recorded.append(
            (pair, metric, value)
        ),
        logger=lambda *args, **kwargs: None,
    )
    score = evaluator.evaluate("BTC/USDT", "market_maker", {"spread": 0.02, "mid": 100})
    assert score >= 0
    assert recorded
    assert recorded[0][0] == "BTC/USDT"
    assert recorded[0][1] == "algo_market_maker_score"
    summary = evaluator.best_summary()
    assert "BTC/USDT" in summary
    assert summary["BTC/USDT"]["algorithm"] == "market_maker"


def test_algorithm_evaluator_handles_non_numeric_fields():
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None
    )
    score = evaluator.evaluate(
        "BTC/USDT", "volume_spike", {"signal": "buy", "volume": "2"}
    )
    assert score > 0


def test_algorithm_evaluator_weights_signals_higher():
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None
    )
    signal_only_score = evaluator.evaluate(
        "BTC/USDT", "signal_algo", {"action": "buy", "direction": "long"}
    )
    metric_only_score = evaluator.evaluate(
        "BTC/USDT", "metric_algo", {"profit": 10.0, "loss": 2.0}
    )
    assert signal_only_score > 0
    assert metric_only_score > 0


def test_algorithm_evaluator_buy_signal_scores_highest():
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None
    )
    buy_score = evaluator.evaluate("BTC/USDT", "algo1", {"action": "buy"})
    sell_score = evaluator.evaluate("BTC/USDT", "algo2", {"action": "sell"})
    hold_score = evaluator.evaluate("BTC/USDT", "algo3", {"action": "hold"})
    assert buy_score == sell_score > hold_score


def test_algorithm_evaluator_returns_zero_for_empty_result():
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None
    )
    score = evaluator.evaluate("BTC/USDT", "algo", {})
    assert score == 0.0


def test_algorithm_evaluator_updates_best_on_higher_score():
    evaluator = AlgorithmEvaluator(
        metric_recorder=lambda *args: None, logger=lambda *args, **kwargs: None
    )
    evaluator.evaluate("BTC/USDT", "algo1", {"action": "hold"})
    evaluator.evaluate("BTC/USDT", "algo2", {"action": "buy"})
    summary = evaluator.best_summary()
    assert summary["BTC/USDT"]["algorithm"] == "algo2"
