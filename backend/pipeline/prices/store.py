"""Where fetched prices and listing matches are kept.

MemoryPriceStore is used with the sample data (lost on restart).
PostgresPriceStore writes the `prices` and `retailer_listings` tables.
Both keep only the latest price per game and retailer (no history).
"""

from __future__ import annotations

import threading
from typing import Protocol

from .base import Listing, PriceRow


class PriceStore(Protocol):
    def get_prices(self, bgg_id: int) -> dict[str, PriceRow]: ...

    def save_price(self, row: PriceRow) -> None: ...

    def get_listing(self, bgg_id: int, retailer: str) -> tuple[Listing, bool] | None:
        """(listing, confirmed) or None."""
        ...

    def save_listing(self, bgg_id: int, listing: Listing) -> None: ...


class MemoryPriceStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._prices: dict[tuple[int, str], PriceRow] = {}
        self._listings: dict[tuple[int, str], tuple[Listing, bool]] = {}

    def get_prices(self, bgg_id: int) -> dict[str, PriceRow]:
        with self._lock:
            return {r: row for (g, r), row in self._prices.items() if g == bgg_id}

    def save_price(self, row: PriceRow) -> None:
        with self._lock:
            self._prices[(row.bgg_id, row.retailer)] = row

    def get_listing(self, bgg_id: int, retailer: str):
        with self._lock:
            return self._listings.get((bgg_id, retailer))

    def save_listing(self, bgg_id: int, listing: Listing) -> None:
        with self._lock:
            old = self._listings.get((bgg_id, listing.retailer))
            confirmed = bool(old and old[1] and old[0].url == listing.url)
            self._listings[(bgg_id, listing.retailer)] = (listing, confirmed)


class PostgresPriceStore:
    def __init__(self, engine) -> None:
        self.engine = engine

    def get_prices(self, bgg_id: int) -> dict[str, PriceRow]:
        from sqlalchemy import text

        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    "select bgg_id, retailer, price, regular_price, in_stock, url, fetched_at "
                    "from prices where bgg_id = :id"
                ),
                {"id": bgg_id},
            ).mappings()
            return {
                r["retailer"]: PriceRow(
                    bgg_id=r["bgg_id"],
                    retailer=r["retailer"],
                    price=None if r["price"] is None else float(r["price"]),
                    regular_price=None if r["regular_price"] is None else float(r["regular_price"]),
                    in_stock=r["in_stock"],
                    url=r["url"],
                    fetched_at=r["fetched_at"],
                )
                for r in rows
            }

    def save_price(self, row: PriceRow) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "insert into prices (bgg_id, retailer, price, regular_price, in_stock, url, fetched_at) "
                    "values (:bgg_id, :retailer, :price, :regular_price, :in_stock, :url, :fetched_at) "
                    "on conflict (bgg_id, retailer) do update set price = excluded.price, "
                    "regular_price = excluded.regular_price, in_stock = excluded.in_stock, "
                    "url = excluded.url, fetched_at = excluded.fetched_at"
                ),
                row.__dict__,
            )

    def get_listing(self, bgg_id: int, retailer: str):
        from sqlalchemy import text

        with self.engine.connect() as conn:
            r = conn.execute(
                text(
                    "select listing_url, match_confidence, confirmed from retailer_listings "
                    "where bgg_id = :id and retailer = :r"
                ),
                {"id": bgg_id, "r": retailer},
            ).first()
        if not r:
            return None
        return Listing(retailer=retailer, url=r[0], title="", confidence=float(r[1])), bool(r[2])

    def save_listing(self, bgg_id: int, listing: Listing) -> None:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            # Keep a hand confirmation only while the URL stays the same.
            conn.execute(
                text(
                    "insert into retailer_listings (bgg_id, retailer, listing_url, match_confidence) "
                    "values (:id, :r, :url, :c) "
                    "on conflict (bgg_id, retailer) do update set "
                    "confirmed = retailer_listings.confirmed and retailer_listings.listing_url = excluded.listing_url, "
                    "listing_url = excluded.listing_url, match_confidence = excluded.match_confidence, "
                    "matched_at = now()"
                ),
                {"id": bgg_id, "r": listing.retailer, "url": listing.url, "c": listing.confidence},
            )
