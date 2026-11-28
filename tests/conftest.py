import os

# Existing scoring tests must be independent of any cached news on disk.
# Sentiment tests opt back in with monkeypatch.setenv("SCREENER_SENTIMENT", "1").
os.environ["SCREENER_SENTIMENT"] = "0"
os.environ["SENTIMENT_FETCH_ON_SCREEN"] = "0"
