"""On-demand prices with a one-day cache.

`PriceService.prices_for(game)` answers at once from the cache. When a
retailer's price is missing or older than PRICE_CACHE_HOURS it starts a
background refresh and marks the answer `refreshing`, so the frontend can
show a loading state and ask again a few seconds later. Prices are only
ever fetched for games someone is looking at.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import settings
from recommender.models import Game

from .base import Listing, PriceRow, Retailer, ScrapeBlocked
from .links import amazon_search_url, bgg_url
from .matching import AUTO_ACCEPT
from .store import PriceStore

log = logging.getLogger(__name__)

# A price at least this far under the retailer's own regular price is a deal.
DEAL_THRESHOLD = 0.15


def now() -> datetime:
    return datetime.now(timezone.utc)


class PriceService:
    def __init__(self, store: PriceStore, retailers: list[Retailer], enabled: bool = True, max_workers: int = 2):
        self.store = store
        self.retailers = retailers
        self.enabled = enabled
        self.ttl = timedelta(hours=settings.PRICE_CACHE_HOURS)
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="prices")
        self._inflight: set[tuple[int, str]] = set()
        # Results with no row to store: "not sold there" or "blocked", with when we learned it.
        self._status: dict[tuple[int, str], tuple[str, datetime, str | None]] = {}
        self._lock = threading.Lock()

    # --- refreshing -------------------------------------------------------

    def _is_fresh(self, ts: datetime | None) -> bool:
        return ts is not None and now() - ts < self.ttl

    def _refresh(self, game: Game, retailer: Retailer) -> None:
        key = (game.bgg_id, retailer.key)
        try:
            listing = self._find_listing(game, retailer)
            if listing is None:
                self._set_status(key, "not_found")
                return
            info = retailer.get_price(listing.url)
            self.store.save_price(
                PriceRow(
                    bgg_id=game.bgg_id,
                    retailer=retailer.key,
                    price=info.price,
                    regular_price=info.regular_price,
                    in_stock=info.in_stock,
                    url=listing.url,
                    fetched_at=now(),
                )
            )
            self._set_status(key, "ok")
        except ScrapeBlocked as exc:
            log.warning("price fetch blocked for %s at %s: %s", game.name, retailer.key, exc)
            self._set_status(key, "blocked", str(exc))
        except Exception as exc:  # a broken retailer must never break the page
            log.exception("price fetch failed for %s at %s", game.name, retailer.key)
            self._set_status(key, "error", type(exc).__name__)
        finally:
            with self._lock:
                self._inflight.discard(key)

    def _find_listing(self, game: Game, retailer: Retailer) -> Listing | None:
        saved = self.store.get_listing(game.bgg_id, retailer.key)
        if saved and (saved[1] or saved[0].confidence >= AUTO_ACCEPT):
            return saved[0]
        candidates = retailer.search(game)
        if not candidates:
            return None
        best = candidates[0]
        self.store.save_listing(game.bgg_id, best)
        saved = self.store.get_listing(game.bgg_id, retailer.key)
        confirmed = bool(saved and saved[1])
        # Low-confidence matches are stored for a hand check but not shown.
        return best if confirmed or best.confidence >= AUTO_ACCEPT else None

    def _set_status(self, key, status: str, detail: str | None = None) -> None:
        with self._lock:
            self._status[key] = (status, now(), detail)

    def _schedule(self, game: Game, retailer: Retailer) -> bool:
        key = (game.bgg_id, retailer.key)
        with self._lock:
            if key in self._inflight:
                return True
            self._inflight.add(key)
        self._pool.submit(self._refresh, game, retailer)
        return True

    # --- public -----------------------------------------------------------

    def prices_for(self, game: Game) -> dict:
        rows = self.store.get_prices(game.bgg_id)
        offers, refreshing = [], False
        for retailer in self.retailers:
            key = (game.bgg_id, retailer.key)
            row = rows.get(retailer.key)
            with self._lock:
                status = self._status.get(key)
                inflight = key in self._inflight
            fresh_row = row is not None and self._is_fresh(row.fetched_at)
            fresh_status = status is not None and self._is_fresh(status[1])
            # A "not found" / "blocked" / "error" result newer than the row wins.
            status_newer = fresh_status and (row is None or status[1] > row.fetched_at) and status[0] != "ok"

            if self.enabled and not inflight and not fresh_row and not fresh_status:
                inflight = self._schedule(game, retailer)

            if inflight:
                refreshing = True
            if status_newer and not inflight:
                state = status[0]
            elif row is not None:
                state = "ok"
            elif inflight:
                state = "pending"
            elif not self.enabled:
                state = "disabled"
            else:
                state = status[0] if status else "pending"

            offers.append(self._offer(retailer, row if state == "ok" else None, state))

        best = _cheapest_in_stock(offers)
        for o in offers:
            o["is_best"] = best is not None and o is best
        return {
            "bgg_id": game.bgg_id,
            "offers": offers,
            "refreshing": refreshing,
            "amazon_url": amazon_search_url(game.name),
            "bgg_url": bgg_url(game.bgg_id),
        }

    def _offer(self, retailer: Retailer, row: PriceRow | None, state: str) -> dict:
        is_deal = bool(
            row
            and row.price is not None
            and row.regular_price
            and row.price <= row.regular_price * (1 - DEAL_THRESHOLD)
        )
        return {
            "retailer": retailer.key,
            "retailer_label": retailer.label,
            "status": state,
            "price": row.price if row else None,
            "regular_price": row.regular_price if row else None,
            "in_stock": row.in_stock if row else None,
            "url": row.url if row else None,
            "fetched_at": row.fetched_at.isoformat() if row else None,
            "is_deal": is_deal,
        }


def _cheapest_in_stock(offers: list[dict]) -> dict | None:
    candidates = [o for o in offers if o["status"] == "ok" and o["price"] is not None and o["in_stock"] is not False]
    return min(candidates, key=lambda o: o["price"]) if candidates else None
