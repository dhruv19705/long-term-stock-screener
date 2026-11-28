import pytest

from screener.models import ScoreResult, StockMetrics
from screener.scoring.factors import weighted_mean
from screener.scoring.sentiment_overlay import inject_sentiment, sentiment_nudge

WEIGHTS = {"quality": 0.4, "value": 0.3, "momentum": 0.3}
PARTS = {"quality": 0.6, "value": 0.6, "momentum": 0.6}


@pytest.fixture(autouse=True)
def _enable(monkeypatch):
    monkeypatch.setenv("SCREENER_SENTIMENT", "1")


def _m(sent=None, factor=None, n=0):
    return StockMetrics(
        ticker="X.NS", sector="IT", news_sentiment=sent, news_sentiment_factor=factor, news_count=n
    )


def _score(grade="A", val="Fair"):
    return ScoreResult(sector="IT", sector_focus="it", quality_grade=grade, valuation_label=val)


def test_no_news_leaves_composite_unchanged():
    base, _ = weighted_mean(PARTS, WEIGHTS)
    got, used = weighted_mean(*inject_sentiment(PARTS, WEIGHTS, _m()))
    assert got == pytest.approx(base)
    assert "sentiment" not in used


def test_thin_coverage_ignored():
    _, used = weighted_mean(*inject_sentiment(PARTS, WEIGHTS, _m(0.5, 0.75, n=2)))
    assert "sentiment" not in used


def test_factor_weight_is_bounded():
    parts = {**PARTS, "momentum": None}
    positive, used = weighted_mean(*inject_sentiment(parts, WEIGHTS, _m(0.9, 1.0, n=10)))
    negative, _ = weighted_mean(*inject_sentiment(parts, WEIGHTS, _m(-0.9, 0.0, n=10)))
    assert used["sentiment"] == 1.0
    assert positive == pytest.approx(0.6 * 0.80 + 0.20)
    assert negative == pytest.approx(0.6 * 0.80)


def test_disabled_is_noop(monkeypatch):
    monkeypatch.setenv("SCREENER_SENTIMENT", "0")
    parts, weights = inject_sentiment(PARTS, WEIGHTS, _m(0.9, 1.0, n=10))
    assert "sentiment" not in parts
    assert sentiment_nudge("BUY", _score(), _m(-0.9, 0.05, n=10)) == "BUY"


def test_negative_news_drops_one_notch():
    s = _score()
    assert sentiment_nudge("STRONG BUY", s, _m(-0.6, 0.2, n=10)) == "BUY"
    assert "news_negative" in s.risk_flags
    assert "sentiment_downgrade" in s.data_quality_flags


def test_negative_news_does_not_push_hold_lower():
    assert sentiment_nudge("HOLD", _score(), _m(-0.9, 0.05, n=10)) == "HOLD"


def test_positive_news_upgrade_guards():
    assert sentiment_nudge("HOLD", _score("A", "Fair"), _m(0.6, 0.8, n=10)) == "BUY"
    assert sentiment_nudge("HOLD", _score("C", "Fair"), _m(0.6, 0.8, n=10)) == "HOLD"
    assert sentiment_nudge("HOLD", _score("A", "Over"), _m(0.6, 0.8, n=10)) == "HOLD"
    gated = _score("A", "Fair")
    gated.hard_gate_fail = True
    assert sentiment_nudge("HOLD", gated, _m(0.6, 0.8, n=10)) == "HOLD"
    assert sentiment_nudge("BUY", _score(), _m(0.9, 0.95, n=10)) == "BUY"  # never above one notch path


def test_nudge_needs_coverage():
    assert sentiment_nudge("BUY", _score(), _m(-0.9, 0.05, n=3)) == "BUY"
