"""Miniature Market prices.

Their robots.txt (checked 2026-12-01) disallows /search/ for all bots and
asks for a 10 second Crawl-delay, but allows product pages and publishes
a sitemap. So we never use their site search. Instead we:

1. Download the sitemap once a day (two gzipped files) and keep the
   product URLs in memory. Product URLs carry the name in one of two
   shapes (the site moved to Shopware 6 and both are live):
   - old: /catan-starfarers-cn3005.html (lowercase slug, SKU at the end)
   - new: /Flip-7-With-a-Vengeance/USOPA172938 (name, then SKU)
   The first version read only the old shape, which is the likely reason
   base games such as Pandemic and Wingspan were missing (not yet
   confirmed against the live sitemap).
2. Fuzzy-match the game's name against those slugs.
3. Fetch the best product page and read its price from the page's
   structured data (Open Graph and schema.org tags).

The PoliteClient enforces robots.txt and the Crawl-delay on every request.
"""

from __future__ import annotations

import gzip
import re
import threading
import time
from xml.etree import ElementTree

from recommender.models import Game

from .base import Listing, PriceInfo
from .http import PoliteClient
from .matching import best_matches, match_score
from .parsing import page_title, parse_product_page

BASE = "https://www.miniaturemarket.com"
SITEMAP_INDEX = f"{BASE}/sitemap.xml"
SITEMAP_TTL_SECONDS = 24 * 3600
PAGE_CACHE_SECONDS = 600

_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
_OLD_PRODUCT_URL = re.compile(r"^https://www\.miniaturemarket\.com/([a-z0-9-]+)\.html$")
# Name segment, then a SKU: one token with at least one digit and no hyphens.
_NEW_PRODUCT_URL = re.compile(
    r"^https://www\.miniaturemarket\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9_.]*\d[A-Za-z0-9_.]*)/?$"
)
# First path segments that are site sections, never product names.
_NOT_PRODUCTS = {
    "account", "blog", "checkout", "search", "wishlist", "onestepcheckout", "cgi-bin",
    "navigation", "detail", "media", "theme", "sitemap", "widgets", "landingpage",
}


def slug_to_name(slug: str) -> str:
    """'catan-starfarers-cn3005' -> 'catan starfarers' (drop the trailing SKU)."""
    words = slug.split("-")
    while len(words) > 1 and any(ch.isdigit() for ch in words[-1]):
        words.pop()
    return " ".join(words)


def product_name_from_url(url: str) -> str | None:
    """The product name a URL carries, or None if it is not a product URL."""
    m = _OLD_PRODUCT_URL.match(url)
    if m:
        return slug_to_name(m.group(1))
    m = _NEW_PRODUCT_URL.match(url)
    if m and m.group(1).lower() not in _NOT_PRODUCTS:
        # The SKU is its own segment, so digits in the name ("Flip 7") are kept.
        return m.group(1).replace("-", " ").lower()
    return None


def parse_sitemap_locs(xml_bytes: bytes) -> list[str]:
    if xml_bytes[:2] == b"\x1f\x8b":
        xml_bytes = gzip.decompress(xml_bytes)
    root = ElementTree.fromstring(xml_bytes)
    return [el.text.strip() for el in root.iterfind(".//sm:loc", _NS) if el.text]


class MiniatureMarket:
    key = "miniature_market"
    label = "Miniature Market"

    def __init__(self, client: PoliteClient):
        self.client = client
        self._lock = threading.Lock()
        self._products: list[tuple[str, str]] = []  # (name from slug, url)
        self._loaded_at = 0.0
        self._pages: dict[str, tuple[float, str]] = {}

    # --- sitemap ----------------------------------------------------------

    def _load_sitemap(self) -> None:
        index = self.client.get(SITEMAP_INDEX).content
        products: list[tuple[str, str]] = []
        for sub in parse_sitemap_locs(index):
            for url in parse_sitemap_locs(self.client.get(sub).content):
                name = product_name_from_url(url)
                if name:
                    products.append((name, url))
        self._products = products
        self._loaded_at = time.monotonic()

    def products(self) -> list[tuple[str, str]]:
        with self._lock:
            if not self._products or time.monotonic() - self._loaded_at > SITEMAP_TTL_SECONDS:
                self._load_sitemap()
            return self._products

    # --- pages ------------------------------------------------------------

    def _page(self, url: str) -> str:
        cached = self._pages.get(url)
        if cached and time.monotonic() - cached[0] < PAGE_CACHE_SECONDS:
            return cached[1]
        html = self.client.get(url).text
        self._pages = {u: v for u, v in self._pages.items() if time.monotonic() - v[0] < PAGE_CACHE_SECONDS}
        self._pages[url] = (time.monotonic(), html)
        return html

    # --- Retailer interface -----------------------------------------------

    def search(self, game: Game) -> list[Listing]:
        candidates = best_matches(game.name, self.products(), limit=1)
        listings = []
        for _slug_name, url, _slug_score in candidates:
            title = page_title(self._page(url)).split("|")[0].strip()
            listings.append(
                Listing(retailer=self.key, url=url, title=title, confidence=match_score(game.name, title))
            )
        listings.sort(key=lambda l: -l.confidence)
        return listings

    def get_price(self, listing_url: str) -> PriceInfo:
        return parse_product_page(
            self._page(listing_url),
            regular_price_selectors=(".list-price-price", ".product-detail-list-price"),
        )
