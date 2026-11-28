from datetime import datetime, timezone

from screener.sentiment.sources.google_rss import build_query, clean_company_name, parse_feed

NOW = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>news</title>
<item><title>Infosys beats Q2 estimates, raises guidance - Economic Times</title>
  <link>https://example.com/1</link><pubDate>Mon, 02 Nov 2026 08:00:00 GMT</pubDate>
  <source url="https://economictimes.com">Economic Times</source></item>
<item><title>Infosys beats Q2 estimates, raises guidance - Mint</title>
  <link>https://example.com/2</link><pubDate>Mon, 02 Nov 2026 09:00:00 GMT</pubDate>
  <source url="https://livemint.com">Mint</source></item>
<item><title>Sensex ends flat as IT stocks mixed - Moneycontrol</title>
  <link>https://example.com/3</link><pubDate>Mon, 02 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Infosys wins large deal in Europe - Business Standard</title>
  <link>https://example.com/4</link><pubDate>Sat, 01 Aug 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_clean_company_name():
    assert clean_company_name("Infosys Limited") == "Infosys"
    assert clean_company_name("Tata Motors Ltd.") == "Tata Motors"
    assert clean_company_name(None) is None


def test_build_query_override_and_fallback():
    assert build_query("M&M.NS", None, {"M&M.NS": "Mahindra & Mahindra"}) == "Mahindra & Mahindra"
    assert build_query("INFY.NS", "Infosys Limited") == "Infosys"
    assert build_query("INFY.NS", None) == "INFY"


def test_parse_filters_dedupes_and_drops_old():
    arts = parse_feed(FEED, "INFY.NS", "Infosys", lookback_days=30, now=NOW)
    titles = [a.title for a in arts]
    assert titles == ["Infosys beats Q2 estimates, raises guidance"]  # dup + irrelevant + stale removed
    assert arts[0].source == "Economic Times"
    assert arts[0].published.tzinfo is not None


def test_regional_headlines_keep_distinct_non_latin_titles():
    content = FEED.replace("Infosys beats Q2 estimates, raises guidance", "東京株式市場")
    content = content.replace("Sensex ends flat as IT stocks mixed", "円高が進行")
    articles = parse_feed(content, None, "日本 株式市場", lookback_days=3, now=NOW)
    assert [article.title for article in articles] == ["円高が進行", "東京株式市場"]
