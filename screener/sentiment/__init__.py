"""News sentiment pipeline: Google News RSS -> FinBERT -> per-ticker signal.

Public API:
  enrich_sentiment(metrics)        set news_* fields on StockMetrics before scoring
  get_ticker_sentiment(ticker,...) full aggregate (headlines etc.) for API / CLI
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from screener.sentiment.settings import sentiment_enabled, sentiment_settings

logger = logging.getLogger("screener.sentiment")


def apply_to_metrics(m, agg: Optional[Dict[str, Any]]) -> None:
    if not agg:
        return
    m.news_sentiment = agg.get("shrunk")
    m.news_sentiment_factor = agg.get("factor")
    m.news_count = int(agg.get("count") or 0)
    m.news_trend = agg.get("trend")
    m.news_label = agg.get("label")


def enrich_sentiment(metrics: Dict[str, Any], fetch: Optional[bool] = None) -> int:
    """Populate sentiment fields in place. Never raises. Returns tickers enriched."""
    if not sentiment_enabled():
        return 0
    from screener.sentiment import store

    cfg = sentiment_settings()
    fetch = bool(cfg.get("fetch_on_screen", False)) if fetch is None else fetch
    n = 0
    try:
        if fetch:
            from screener.sentiment.service import compute_many

            aggs = compute_many((t, m.company_name) for t, m in metrics.items())
        else:
            aggs = {t: store.get_ticker_aggregate(t, ignore_ttl=True) for t in metrics}
        for t, m in metrics.items():
            agg = aggs.get(t)
            if agg:
                apply_to_metrics(m, agg)
                n += 1
    except Exception as exc:  # sentiment must never break screening
        logger.warning("Sentiment enrichment failed: %s", exc)
    logger.info("Sentiment: enriched %d/%d tickers", n, len(metrics))
    return n


def get_ticker_sentiment(
    ticker: str,
    company_name: Optional[str] = None,
    refresh: bool = False,
) -> Dict[str, Any]:
    from screener.sentiment.service import compute_ticker_sentiment

    return compute_ticker_sentiment(ticker, company_name, refresh=refresh)


__all__ = ["enrich_sentiment", "get_ticker_sentiment", "apply_to_metrics", "sentiment_enabled"]
