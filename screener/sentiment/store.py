"""On-disk caches: headline scores (forever), per-ticker aggregates (TTL), daily history log."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from screener.sentiment.settings import cache_root, sentiment_settings

logger = logging.getLogger("screener.sentiment.store")
_LOCK = threading.Lock()
_ARTICLE_CACHE: Optional[Dict[str, Dict[str, float]]] = None


def _safe(ticker: str) -> str:
    return ticker.replace("/", "_").replace("\\", "_").replace("&", "_and_")


def text_key(text: str) -> str:
    return hashlib.sha1(text.strip().lower().encode("utf-8")).hexdigest()


# ---- headline score cache -------------------------------------------------

def _articles_path() -> Path:
    return cache_root() / "article_scores.json"


def _article_cache() -> Dict[str, Dict[str, float]]:
    global _ARTICLE_CACHE
    if _ARTICLE_CACHE is None:
        path = _articles_path()
        try:
            _ARTICLE_CACHE = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except Exception as exc:
            logger.warning("Article score cache unreadable, starting fresh: %s", exc)
            _ARTICLE_CACHE = {}
    return _ARTICLE_CACHE


def get_article_scores(texts: List[str]) -> Dict[str, Dict[str, float]]:
    with _LOCK:
        cache = _article_cache()
        return {t: cache[text_key(t)] for t in texts if text_key(t) in cache}


def put_article_scores(scores: Dict[str, Dict[str, float]]) -> None:
    if not scores:
        return
    with _LOCK:
        cache = _article_cache()
        for t, probs in scores.items():
            cache[text_key(t)] = probs
        try:
            _articles_path().write_text(json.dumps(cache), encoding="utf-8")
        except Exception as exc:
            logger.warning("Article score cache write failed: %s", exc)


# ---- per-ticker aggregate cache ---------------------------------------------

def _ticker_path(ticker: str) -> Path:
    d = cache_root() / "tickers"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_safe(ticker)}.json"


def get_ticker_aggregate(ticker: str, ignore_ttl: bool = False) -> Optional[Dict[str, Any]]:
    path = _ticker_path(ticker)
    if not path.exists():
        return None
    ttl_h = float(sentiment_settings().get("cache_ttl_hours", 6))
    if not ignore_ttl and (time.time() - path.stat().st_mtime) / 3600.0 > ttl_h:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Sentiment cache read failed for %s: %s", ticker, exc)
        return None


def put_ticker_aggregate(ticker: str, agg: Dict[str, Any]) -> None:
    try:
        _ticker_path(ticker).write_text(json.dumps(agg), encoding="utf-8")
    except Exception as exc:
        logger.warning("Sentiment cache write failed for %s: %s", ticker, exc)
    _append_history(ticker, agg)


def clear_ticker_cache() -> int:
    n = 0
    for p in (cache_root() / "tickers").glob("*.json"):
        p.unlink(missing_ok=True)
        n += 1
    return n


# ---- history log (for evaluation vs forward returns) -------------------------

def history_path() -> Path:
    return cache_root() / "history.jsonl"


def _append_history(ticker: str, agg: Dict[str, Any]) -> None:
    row = {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "ticker": ticker,
        "score": agg.get("score"),
        "shrunk": agg.get("shrunk"),
        "count": agg.get("count"),
        "trend": agg.get("trend"),
    }
    try:
        with _LOCK, open(history_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except Exception as exc:
        logger.warning("Sentiment history write failed: %s", exc)
