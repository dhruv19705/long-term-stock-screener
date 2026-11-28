"""Google News RSS search (no API key). Indian edition, English headlines."""

from __future__ import annotations

import logging
import re
import time
from calendar import timegm
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional
from urllib.parse import quote_plus

from screener.sentiment.settings import sentiment_settings
from screener.sentiment.sources.base import NewsArticle

logger = logging.getLogger("screener.sentiment.rss")

RSS_URL = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
}

_SUFFIXES = re.compile(
    r"\b(limited|ltd\.?|inc\.?|corporation|corp\.?|plc)\s*$",
    re.IGNORECASE,
)
_PUBLISHER_TAIL = re.compile(r"\s+-\s+[^-]{2,60}$")
# Words too generic to prove a headline is about this company
_STOP = {
    "india", "indian", "bank", "the", "and", "company", "industries", "industry",
    "finance", "financial", "services", "motors", "steel", "power", "energy",
    "life", "insurance", "general", "tech", "technologies", "pharma", "pharmaceuticals",
    "labs", "laboratories", "enterprises", "holdings", "corporation", "national",
    "infra", "capital", "housing", "small", "first", "united", "international",
}


def symbol_of(ticker: str) -> str:
    return re.sub(r"\.(NS|BO)$", "", ticker, flags=re.IGNORECASE)


def clean_company_name(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    out = name.strip()
    for _ in range(2):
        out = _SUFFIXES.sub("", out).strip(" ,.")
    return out or None


def build_query(ticker: str, company_name: Optional[str], overrides: Optional[dict] = None) -> str:
    overrides = overrides or {}
    if ticker in overrides:
        return str(overrides[ticker])
    return clean_company_name(company_name) or symbol_of(ticker)


def relevance_tokens(ticker: str, query: str) -> List[str]:
    """Tokens of which at least one must appear in a headline."""
    toks = {symbol_of(ticker).lower(), query.lower()}
    words = [w for w in re.split(r"[^A-Za-z0-9&]+", query.lower()) if w]
    toks.update(w for w in words if w not in _STOP and len(w) >= 3)
    return [t for t in toks if t]


def is_relevant(title: str, tokens: Iterable[str]) -> bool:
    t = title.lower()
    for tok in tokens:
        if re.search(r"(?<![a-z0-9])" + re.escape(tok) + r"(?![a-z0-9])", t):
            return True
    return False


def strip_publisher(title: str) -> str:
    """Google appends ' - Publisher' to titles."""
    return _PUBLISHER_TAIL.sub("", title.strip())


def normalize_title(title: str) -> str:
    return re.sub(r"[\W_]+", " ", strip_publisher(title).casefold()).strip()


def parse_feed(
    content,
    ticker: Optional[str],
    query: str,
    lookback_days: int = 30,
    max_articles: int = 30,
    now: Optional[datetime] = None,
) -> List[NewsArticle]:
    import feedparser

    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=lookback_days)
    feed = feedparser.parse(content)
    tokens = relevance_tokens(ticker, query) if ticker else None
    seen: set = set()
    out: List[NewsArticle] = []
    for e in feed.entries:
        raw_title = (e.get("title") or "").strip()
        if not raw_title:
            continue
        published = None
        if e.get("published_parsed"):
            published = datetime.fromtimestamp(timegm(e.published_parsed), tz=timezone.utc)
            if published < cutoff:
                continue
        headline = strip_publisher(raw_title)
        if tokens is not None and not is_relevant(headline, tokens):
            continue
        key = normalize_title(headline)
        if key in seen:
            continue
        seen.add(key)
        src = e.get("source")
        source = src.get("title") if hasattr(src, "get") else None
        out.append(NewsArticle(title=headline, published=published, source=source, link=e.get("link")))
    out.sort(key=lambda a: a.published or cutoff, reverse=True)
    return out[:max_articles]


class GoogleNewsRSS:
    name = "google_rss"

    def __init__(self) -> None:
        self.cfg = sentiment_settings()

    def fetch(self, ticker: str, company_name: Optional[str]) -> List[NewsArticle]:
        import requests

        cfg = self.cfg
        lookback = int(cfg.get("lookback_days", 30))
        query = build_query(ticker, company_name, cfg.get("query_overrides"))
        url = RSS_URL.format(q=quote_plus(f'"{query}" when:{lookback}d'))
        try:
            resp = requests.get(url, headers=HEADERS, timeout=float(cfg.get("request_timeout_s", 10)))
            resp.raise_for_status()
        except Exception as exc:
            logger.warning("News fetch failed for %s: %s", ticker, exc)
            return []
        finally:
            time.sleep(float(cfg.get("request_delay_s", 0.3)))
        return parse_feed(
            resp.content,
            ticker,
            query,
            lookback_days=lookback,
            max_articles=int(cfg.get("max_articles", 30)),
        )
