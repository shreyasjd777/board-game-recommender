"""CoolStuffInc prices.

NOT LIVE-TESTED. On 2026-12-01 coolstuffinc.com was down after a server
failure: every URL, including robots.txt, returned an outage FAQ page.
Rechecked 2026-12-01 08:45 UTC: robots.txt still serves that page.
This module is written against the site's previous layout (name search
at /main_search.php, product pages at /p/<id>) and must be checked once
the site is back.

Safety: the PoliteClient treats an HTML page in place of robots.txt as
"robots.txt unknown" and refuses to fetch anything, so while the outage
lasts this module returns no prices instead of guessing.
"""

from __future__ import annotations

from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup

from recommender.models import Game

from .base import Listing, PriceInfo
from .http import PoliteClient
from .matching import best_matches
from .parsing import parse_product_page

BASE = "https://www.coolstuffinc.com"


def search_url(name: str) -> str:
    query = urlencode({"pa": "searchOnName", "page": 1, "resultsPerPage": 25, "q": name})
    return f"{BASE}/main_search.php?{query}"


def parse_search_results(html: str) -> list[tuple[str, str]]:
    """(title, absolute url) for each product link on a search results page."""
    soup = BeautifulSoup(html, "html.parser")
    seen, results = set(), []
    for a in soup.select('a[href*="/p/"]'):
        title = a.get("title") or a.get_text(" ", strip=True)
        url = urljoin(BASE, a["href"].split("?")[0])
        if title and url not in seen:
            seen.add(url)
            results.append((title, url))
    return results


class CoolStuffInc:
    key = "coolstuffinc"
    label = "CoolStuffInc"

    def __init__(self, client: PoliteClient):
        self.client = client

    def search(self, game: Game) -> list[Listing]:
        html = self.client.get(search_url(game.name)).text
        return [
            Listing(retailer=self.key, url=url, title=title, confidence=score)
            for title, url, score in best_matches(game.name, parse_search_results(html))
        ]

    def get_price(self, listing_url: str) -> PriceInfo:
        return parse_product_page(
            self.client.get(listing_url).text,
            regular_price_selectors=(".msrp", ".retail-price", "[itemprop=highPrice]"),
        )
