"""Orchestration: fetch headlines -> score only unseen ones -> aggregate -> cache."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from screener.sentiment import store
from screener.sentiment.aggregate import aggregate_articles
from screener.sentiment.settings import sentiment_settings
from screener.sentiment.sources import NewsArticle, get_source

logger = logging.getLogger("screener.sentiment")

ScoreFn = Callable[[List[str]], List[Dict[str, float]]]


def _default_scorer() -> ScoreFn:
    from screener.sentiment.model import score_texts

    return score_texts


def _score_articles(articles: List[NewsArticle], scorer: ScoreFn) -> List[Dict[str, Any]]:
    texts = [a.title for a in articles]
    cached = store.get_article_scores(texts)
    missing = [t for t in dict.fromkeys(texts) if t not in cached]
    if missing:
        fresh = dict(zip(missing, scorer(missing)))
        store.put_article_scores(fresh)
        cached.update(fresh)
    rows = []
    for a in articles:
        probs = cached.get(a.title)
        if not probs:
            continue
        d = a.to_dict()
        d.update(probs)
        d["score"] = probs.get("positive", 0.0) - probs.get("negative", 0.0)
        rows.append(d)
    return rows


def _aggregate(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    cfg = sentiment_settings()
    return aggregate_articles(
        rows,
        half_life_days=float(cfg.get("half_life_days", 3.0)),
        recent_days=int(cfg.get("recent_days", 7)),
        shrink_k=float(cfg.get("shrink_k", 5)),
        label_threshold=float(cfg.get("label_threshold", 0.15)),
    )


def compute_ticker_sentiment(
    ticker: str,
    company_name: Optional[str] = None,
    refresh: bool = False,
    scorer: Optional[ScoreFn] = None,
    source=None,
) -> Dict[str, Any]:
    """Return the aggregate for one ticker, using the TTL cache unless refresh=True."""
    if not refresh:
        hit = store.get_ticker_aggregate(ticker)
        if hit is not None:
            return hit
    cfg = sentiment_settings()
    source = source or get_source(cfg.get("provider"))
    articles = source.fetch(ticker, company_name)
    rows = _score_articles(articles, scorer or _default_scorer()) if articles else []
    agg = _aggregate(rows)
    agg["ticker"] = ticker
    agg["provider"] = getattr(source, "name", "unknown")
    store.put_ticker_aggregate(ticker, agg)
    return agg


def compute_many(
    items: Iterable[Tuple[str, Optional[str]]],
    refresh: bool = False,
    max_workers: Optional[int] = None,
    scorer: Optional[ScoreFn] = None,
) -> Dict[str, Dict[str, Any]]:
    """Fetch news concurrently, then score in one pass per ticker (model is locked)."""
    cfg = sentiment_settings()
    items = list(items)
    out: Dict[str, Dict[str, Any]] = {}
    todo = []
    for t, name in items:
        hit = None if refresh else store.get_ticker_aggregate(t)
        if hit is not None:
            out[t] = hit
        else:
            todo.append((t, name))
    if not todo:
        return out

    source = get_source(cfg.get("provider"))
    scorer = scorer or _default_scorer()
    workers = max_workers or int(cfg.get("max_workers", 6))
    logger.info("Sentiment: fetching news for %d tickers (%d cached)", len(todo), len(out))

    fetched: Dict[str, List[NewsArticle]] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(source.fetch, t, name): t for t, name in todo}
        for fut in as_completed(futs):
            t = futs[fut]
            try:
                fetched[t] = fut.result()
            except Exception as exc:
                logger.warning("News fetch error %s: %s", t, exc)
                fetched[t] = []

    # Score every unseen headline in one batched pass, then aggregate per ticker
    all_titles = list(dict.fromkeys(a.title for arts in fetched.values() for a in arts))
    cached = store.get_article_scores(all_titles)
    missing = [x for x in all_titles if x not in cached]
    if missing:
        logger.info("Sentiment: scoring %d new headlines", len(missing))
        store.put_article_scores(dict(zip(missing, scorer(missing))))

    for t, _ in todo:
        rows = _score_articles(fetched.get(t, []), scorer)
        agg = _aggregate(rows)
        agg["ticker"] = t
        agg["provider"] = getattr(source, "name", "unknown")
        store.put_ticker_aggregate(t, agg)
        out[t] = agg
    return out
