from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from recommender.models import Game


@dataclass(frozen=True)
class Listing:
    """A retailer product page we think is this game."""

    retailer: str
    url: str
    title: str
    confidence: float  # 0..100


@dataclass(frozen=True)
class PriceInfo:
    price: float | None
    regular_price: float | None
    in_stock: bool | None


@dataclass(frozen=True)
class PriceRow:
    """Latest price for one game at one retailer (mirrors the `prices` table)."""

    bgg_id: int
    retailer: str
    price: float | None
    regular_price: float | None
    in_stock: bool | None
    url: str | None
    fetched_at: datetime


class Retailer(Protocol):
    """Every retailer module has this same interface, so adding or dropping
    a retailer touches one file."""

    key: str
    label: str

    def search(self, game: Game) -> list[Listing]:
        """Candidate product pages for the game, best match first."""
        ...

    def get_price(self, listing_url: str) -> PriceInfo:
        ...


class ScrapeBlocked(Exception):
    """robots.txt disallows the URL, or the site refused us. Never worked around."""
