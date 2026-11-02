"""Turn per-headline FinBERT scores into one per-ticker sentiment signal."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _parse_ts(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _age_days(published: Optional[datetime], now: datetime) -> float:
    if published is None:
        return 7.0  # unknown date: treat as a week old
    return max(0.0, (now - published).total_seconds() / 86400.0)


def _wmean(pairs: List[tuple]) -> Optional[float]:
    den = sum(w for _, w in pairs)
    if den <= 0:
        return None
    return sum(s * w for s, w in pairs) / den


def label_for(score: Optional[float], threshold: float = 0.15) -> str:
    if score is None:
        return "No news"
    if score >= threshold:
        return "Positive"
    if score <= -threshold:
        return "Negative"
    return "Neutral"


def aggregate_articles(
    articles: List[Dict[str, Any]],
    half_life_days: float = 3.0,
    recent_days: int = 7,
    shrink_k: float = 5.0,
    label_threshold: float = 0.15,
    top_n: int = 8,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Each article dict needs `score` (p_pos - p_neg in [-1, 1]) and optional `published`.

    Returns:
      score      recency-weighted mean polarity, -1..1 (None if no articles)
      shrunk     score * n/(n+k) — thin coverage pulls toward 0
      factor     0.5 + 0.5*shrunk, 0..1 (composite input)
      trend      mean(last recent_days) - mean(all); positive = improving
    """
    now = now or datetime.now(timezone.utc)
    scored = [a for a in articles if a.get("score") is not None]
    n = len(scored)
    if n == 0:
        return {
            "score": None,
            "shrunk": None,
            "factor": None,
            "trend": None,
            "label": label_for(None),
            "count": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "headlines": [],
            "as_of": now.isoformat(),
        }

    lam = math.log(2) / max(half_life_days, 1e-6)
    weighted, recent, flat = [], [], []
    pos = neg = neu = 0
    for a in scored:
        s = float(a["score"])
        age = _age_days(_parse_ts(a.get("published")), now)
        weighted.append((s, math.exp(-lam * age)))
        flat.append((s, 1.0))
        if age <= recent_days:
            recent.append((s, 1.0))
        top = max(("positive", "negative", "neutral"), key=lambda k: float(a.get(k, 0.0)))
        if top == "positive":
            pos += 1
        elif top == "negative":
            neg += 1
        else:
            neu += 1

    score = _wmean(weighted)
    shrink = n / (n + shrink_k) if shrink_k > 0 else 1.0
    shrunk = score * shrink if score is not None else None
    mean_all = _wmean(flat)
    mean_recent = _wmean(recent)
    trend = None if mean_recent is None or mean_all is None or len(recent) == n else mean_recent - mean_all

    headlines = sorted(
        scored,
        key=lambda a: _parse_ts(a.get("published")) or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )[:top_n]

    return {
        "score": round(score, 4),
        "shrunk": round(shrunk, 4),
        "factor": round(0.5 + 0.5 * shrunk, 4),
        "trend": None if trend is None else round(trend, 4),
        "label": label_for(shrunk, label_threshold),
        "count": n,
        "positive": pos,
        "negative": neg,
        "neutral": neu,
        "headlines": [
            {
                "title": h.get("title"),
                "source": h.get("source"),
                "link": h.get("link"),
                "published": h.get("published"),
                "score": round(float(h["score"]), 3),
            }
            for h in headlines
        ],
        "as_of": now.isoformat(),
    }
