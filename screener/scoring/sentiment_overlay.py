"""Bounded news-sentiment pillar and one-notch action nudge."""

from __future__ import annotations

from math import isfinite
from typing import Dict, Optional, Tuple

from screener.models import ScoreResult, StockMetrics
from screener.sentiment.settings import sentiment_settings

ACTION_LADDER = ["SELL", "AVOID", "HOLD", "BUY", "STRONG BUY"]


def inject_sentiment(
    parts: Dict[str, Optional[float]],
    weights: Dict[str, float],
    m: StockMetrics,
) -> Tuple[Dict[str, Optional[float]], Dict[str, float]]:
    """Add a `sentiment` part (0..1) when the stock has enough news coverage.

    weighted_mean renormalizes by the weights actually used, so stocks without
    news score exactly as before.
    """
    cfg = sentiment_settings()
    if not cfg.get("enabled", False):
        return parts, weights
    factor = getattr(m, "news_sentiment_factor", None)
    count = int(getattr(m, "news_count", 0) or 0)
    if factor is None or count < int(cfg.get("min_articles", 3)):
        return parts, weights
    w = float(cfg.get("composite_weight", 0.20))
    if not 0 < w < 1:
        return parts, weights
    base = sum(
        weight for key, weight in weights.items()
        if (value := parts.get(key)) is not None and isfinite(value)
    )
    if base <= 0:
        return parts, weights
    parts = dict(parts)
    weights = dict(weights)
    parts["sentiment"] = float(factor)
    weights["sentiment"] = w * base / (1.0 - w)
    return parts, weights


def sentiment_nudge(action: str, score: ScoreResult, m: StockMetrics) -> str:
    """Move the action at most one notch on strong, well-covered news."""
    cfg = sentiment_settings()
    ncfg = cfg.get("nudge") or {}
    if not cfg.get("enabled", False) or not ncfg.get("enabled", True):
        return action
    s = getattr(m, "news_sentiment", None)
    count = int(getattr(m, "news_count", 0) or 0)
    if s is None or count < int(ncfg.get("min_articles", 6)) or action not in ACTION_LADDER:
        return action

    idx = ACTION_LADDER.index(action)
    neg = float(ncfg.get("negative_threshold", -0.45))
    pos = float(ncfg.get("positive_threshold", 0.45))

    if s <= neg:
        if "news_negative" not in score.risk_flags:
            score.risk_flags.append("news_negative")
        if action in ("STRONG BUY", "BUY"):
            _flag(score, "sentiment_downgrade")
            return ACTION_LADDER[idx - 1]
        return action

    if s >= pos:
        if (
            action == "HOLD"
            and score.quality_grade in ("A", "B")
            and score.valuation_label != "Over"
            and not score.hard_gate_fail
            and not score.red_flag
        ):
            _flag(score, "sentiment_upgrade")
            return "BUY"
    return action


def _flag(score: ScoreResult, name: str) -> None:
    if name not in score.data_quality_flags:
        score.data_quality_flags.append(name)
