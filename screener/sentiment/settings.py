"""Sentiment settings: screener/config/sentiment.yaml with .env / env-var overrides."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from screener.config_loader import CONFIG_DIR

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}
_DOTENV_LOADED = False


def _load_dotenv() -> None:
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    _DOTENV_LOADED = True
    try:
        from dotenv import load_dotenv
    except ImportError:  # optional dependency
        return
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_bool(name: str) -> Optional[bool]:
    raw = os.environ.get(name, "").strip().lower()
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    return None


@lru_cache(maxsize=1)
def _file_settings() -> Dict[str, Any]:
    path = CONFIG_DIR / "sentiment.yaml"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def sentiment_settings() -> Dict[str, Any]:
    """Merged settings. Env vars are re-read each call so tests can toggle them."""
    _load_dotenv()
    cfg = dict(_file_settings())
    enabled = _env_bool("SCREENER_SENTIMENT")
    if enabled is not None:
        cfg["enabled"] = enabled
    fetch = _env_bool("SENTIMENT_FETCH_ON_SCREEN")
    if fetch is not None:
        cfg["fetch_on_screen"] = fetch
    model = os.environ.get("SENTIMENT_MODEL", "").strip()
    if model:
        cfg["model_name"] = model
    provider = os.environ.get("NEWS_PROVIDER", "").strip()
    if provider:
        cfg["provider"] = provider
    return cfg


def sentiment_enabled() -> bool:
    return bool(sentiment_settings().get("enabled", False))


def cache_root() -> Path:
    root = Path(sentiment_settings().get("cache_dir", ".cache/sentiment"))
    if not root.is_absolute():
        root = Path.cwd() / root
    root.mkdir(parents=True, exist_ok=True)
    return root
