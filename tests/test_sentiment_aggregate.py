from datetime import datetime, timedelta, timezone

import pytest

from screener.sentiment.aggregate import aggregate_articles, label_for

NOW = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)


def _art(score, days_ago, pos=None, neg=None):
    pos = max(score, 0.0) if pos is None else pos
    neg = max(-score, 0.0) if neg is None else neg
    return {
        "title": f"h{days_ago}{score}",
        "published": (NOW - timedelta(days=days_ago)).isoformat(),
        "score": score,
        "positive": pos,
        "negative": neg,
        "neutral": 1 - pos - neg,
    }


def test_empty_is_none():
    agg = aggregate_articles([], now=NOW)
    assert agg["score"] is None and agg["factor"] is None
    assert agg["count"] == 0
    assert agg["label"] == "No news"


def test_recent_news_dominates():
    arts = [_art(0.9, 0), _art(-0.9, 20)]
    agg = aggregate_articles(arts, half_life_days=3, now=NOW)
    assert agg["score"] > 0.8


def test_shrinkage_pulls_thin_coverage_to_neutral():
    one = aggregate_articles([_art(0.9, 0)], shrink_k=5, now=NOW)
    many = aggregate_articles([_art(0.9, 0) | {"title": str(i)} for i in range(20)], shrink_k=5, now=NOW)
    assert one["shrunk"] == pytest.approx(0.9 / 6, rel=1e-3)
    assert many["shrunk"] > one["shrunk"]
    assert 0.5 < one["factor"] < many["factor"] <= 1.0


def test_trend_detects_improvement():
    arts = [_art(0.8, 1), _art(0.8, 2), _art(-0.8, 15), _art(-0.8, 20)]
    agg = aggregate_articles(arts, now=NOW)
    assert agg["trend"] > 0
    assert agg["positive"] == 2 and agg["negative"] == 2


def test_label_thresholds():
    assert label_for(0.2) == "Positive"
    assert label_for(-0.2) == "Negative"
    assert label_for(0.05) == "Neutral"
