"""Regional and stock business headlines, independent of market-data screening."""

import time
from functools import lru_cache
from urllib.parse import urlencode, urlsplit

import requests
from fastapi import APIRouter, HTTPException, Query

from screener.config_loader import ticker_index
from screener.data.cache import get_cached_metrics
from screener.sentiment.settings import sentiment_settings
from screener.sentiment.sources.google_rss import HEADERS, build_query, parse_feed

router = APIRouter(prefix="/api/news")

# Region labels correspond to representative markets and RSS editions.
REGIONS = {
    "north-america": ("North America", "United States", 40.7, -74.0, "US", "en", "US markets"),
    "south-america": ("South America", "Brazil", -23.6, -46.6, "BR", "pt", "mercado financeiro Brasil"),
    "europe": ("Europe", "United Kingdom", 51.5, -0.1, "GB", "en", "European markets"),
    "africa": ("Africa", "South Africa", -26.2, 28.0, "ZA", "en", "South African markets"),
    "middle-east": ("Middle East", "United Arab Emirates", 25.2, 55.3, "AE", "en", "Middle East markets"),
    "south-asia": ("South Asia", "India", 19.1, 72.9, "IN", "en", "Indian markets"),
    "east-asia": ("East Asia", "Japan", 35.7, 139.7, "JP", "ja", "日本 株式市場"),
    "southeast-asia": ("Southeast Asia", "Singapore", 1.4, 103.8, "SG", "en", "Southeast Asian markets"),
    "oceania": ("Oceania", "Australia", -33.9, 151.2, "AU", "en", "Australian markets"),
}


@lru_cache(maxsize=256)
def _headlines(edition: str, language: str, query: str, ticker: str | None, window: int):
    days = 14 if ticker else 3
    params = urlencode({
        "q": f"{query} when:{days}d",
        "hl": f"{language}-{edition}",
        "gl": edition,
        "ceid": f"{edition}:{language}",
    })
    try:
        response = requests.get(f"https://news.google.com/rss/search?{params}", headers=HEADERS, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(502, "The news provider is temporarily unavailable.") from exc
    relevance_query = query.strip('"')
    articles = parse_feed(response.content, ticker, relevance_query, lookback_days=days, max_articles=20)
    return [
        article.to_dict()
        for article in articles
        if article.link and urlsplit(article.link).scheme in ("https", "http")
    ]


@router.get("/regions")
def news_regions():
    return [
        {"id": key, "name": name, "market": market, "lat": lat, "lon": lon}
        for key, (name, market, lat, lon, *_) in REGIONS.items()
    ]


@router.get("/regions/{region}")
def regional_headlines(region: str):
    if region not in REGIONS:
        raise HTTPException(404, "Unknown news region.")
    name, market, _, _, edition, language, query = REGIONS[region]
    return {"title": name, "market": market, "articles": _headlines(edition, language, query, None, int(time.time() // 300))}


@router.get("/search")
def search_headlines(q: str = Query(min_length=1, max_length=100)):
    query = " ".join(q.replace('"', "").split())
    if not query:
        raise HTTPException(422, "Enter a stock ticker or company name.")
    symbol = query.upper()
    candidates = (symbol, f"{symbol}.NS", f"{symbol}.BO")
    ticker = next((candidate for candidate in candidates if candidate in ticker_index()), None)
    if ticker:
        metrics = get_cached_metrics(ticker) or {}
        query = build_query(ticker, metrics.get("company_name"), sentiment_settings().get("query_overrides"))
    provider_query = f'"{query}"' if ticker else f'"{query}" stock'
    return {
        "title": query,
        "ticker": ticker,
        "articles": _headlines("IN", "en", provider_query, ticker, int(time.time() // 300)),
    }
