from __future__ import annotations

from typing import Optional

from screener.sentiment.sources.base import NewsArticle, NewsSource
from screener.sentiment.sources.google_rss import GoogleNewsRSS


def get_source(provider: Optional[str] = None) -> NewsSource:
    provider = (provider or "google_rss").lower()
    if provider == "google_rss":
        return GoogleNewsRSS()
    raise ValueError(f"Unknown news provider: {provider}")


__all__ = ["NewsArticle", "NewsSource", "GoogleNewsRSS", "get_source"]
