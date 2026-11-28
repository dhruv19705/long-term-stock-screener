"""FinBERT headline classifier (lazy, CPU-friendly, thread-safe singleton)."""

from __future__ import annotations

import logging
import threading
from typing import Dict, List, Optional

from screener.sentiment.settings import sentiment_settings

logger = logging.getLogger("screener.sentiment.model")

_LOCK = threading.Lock()
_MODEL = None
_TOKENIZER = None
_LABELS: Dict[int, str] = {}


def _load() -> None:
    global _MODEL, _TOKENIZER, _LABELS
    if _MODEL is not None:
        return
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    name = sentiment_settings().get("model_name", "ProsusAI/finbert")
    logger.info("Loading sentiment model %s (first run downloads ~440MB)", name)
    _TOKENIZER = AutoTokenizer.from_pretrained(name)
    _MODEL = AutoModelForSequenceClassification.from_pretrained(name)
    _MODEL.eval()
    _LABELS = {int(i): str(l).lower() for i, l in _MODEL.config.id2label.items()}


def score_texts(texts: List[str]) -> List[Dict[str, float]]:
    """Return [{"positive": p, "negative": p, "neutral": p}, ...] per text."""
    if not texts:
        return []
    import torch

    cfg = sentiment_settings()
    batch_size = int(cfg.get("batch_size", 32))
    max_tokens = int(cfg.get("max_tokens", 64))
    out: List[Dict[str, float]] = []
    with _LOCK:
        _load()
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            enc = _TOKENIZER(batch, padding=True, truncation=True, max_length=max_tokens, return_tensors="pt")
            with torch.no_grad():
                probs = torch.softmax(_MODEL(**enc).logits, dim=-1).tolist()
            for row in probs:
                d = {"positive": 0.0, "negative": 0.0, "neutral": 0.0}
                for idx, p in enumerate(row):
                    label = _LABELS.get(idx, str(idx))
                    if label in d:
                        d[label] = float(p)
                out.append(d)
    return out


def polarity(probs: Optional[Dict[str, float]]) -> Optional[float]:
    if not probs:
        return None
    return float(probs.get("positive", 0.0) - probs.get("negative", 0.0))
