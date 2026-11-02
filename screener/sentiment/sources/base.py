from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class NewsArticle:
    title: str
    published: Optional[datetime] = None  # timezone-aware UTC
    source: Optional[str] = None
    link: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["published"] = self.published.isoformat() if self.published else None
        return d


class NewsSource(Protocol):
    """Interface for news providers. Add e.g. a Marketaux source by implementing fetch()."""

    name: str

    def fetch(self, ticker: str, company_name: Optional[str]) -> List[NewsArticle]:
        ...
