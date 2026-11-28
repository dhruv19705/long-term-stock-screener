#!/usr/bin/env python
"""Check whether logged news sentiment predicts forward returns.

Reads .cache/sentiment/history.jsonl (one row per ticker per refresh), pulls prices
from yfinance and reports the Spearman correlation (information coefficient) of
sentiment vs 5- and 20-trading-day forward returns, plus a top-vs-bottom-quintile spread.

Run after a few weeks of daily `python cli.py sentiment all` before raising
`composite_weight` in screener/config/sentiment.yaml.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from screener.sentiment.store import history_path  # noqa: E402


def load_history(min_count: int) -> pd.DataFrame:
    path = history_path()
    if not path.exists():
        raise SystemExit(f"No history at {path}; run `python cli.py sentiment all` daily first.")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    df = pd.DataFrame(rows).dropna(subset=["shrunk"])
    df = df[df["count"] >= min_count]
    df["date"] = pd.to_datetime(df["date"])
    return df.drop_duplicates(["date", "ticker"], keep="last")


def forward_returns(tickers, start, horizons) -> dict:
    import yfinance as yf

    px = yf.download(list(tickers), start=start - pd.Timedelta(days=5), progress=False, auto_adjust=True)["Close"]
    if isinstance(px, pd.Series):
        px = px.to_frame(tickers[0])
    return {h: px.shift(-h) / px - 1.0 for h in horizons}, px.index


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-count", type=int, default=3)
    ap.add_argument("--horizons", type=int, nargs="+", default=[5, 20])
    args = ap.parse_args()

    hist = load_history(args.min_count)
    if hist.empty:
        print("History has no rows with enough coverage yet.")
        return 1
    tickers = sorted(hist["ticker"].unique())
    fwd, idx = forward_returns(tickers, hist["date"].min(), args.horizons)

    for h, table in fwd.items():
        vals = []
        for _, r in hist.iterrows():
            pos = idx.searchsorted(r["date"])  # first trading day on/after the snapshot
            if pos >= len(idx) or r["ticker"] not in table.columns:
                continue
            ret = table.iloc[pos][r["ticker"]]
            if pd.notna(ret):
                vals.append((r["shrunk"], ret))
        if len(vals) < 20:
            print(f"{h:>3}d: only {len(vals)} matured observations — keep logging.")
            continue
        d = pd.DataFrame(vals, columns=["s", "r"])
        ic, p = spearmanr(d["s"], d["r"])
        q = pd.qcut(d["s"].rank(method="first"), 5, labels=False)
        spread = d["r"][q == 4].mean() - d["r"][q == 0].mean()
        print(f"{h:>3}d: n={len(d):5d}  IC={ic:+.3f} (p={p:.3f})  top-bottom quintile={spread * 100:+.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
