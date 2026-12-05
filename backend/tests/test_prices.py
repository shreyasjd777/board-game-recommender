"""Price pipeline tests. No network: retailers are faked or fed saved HTML."""

import gzip
from datetime import timedelta

import pytest

from pipeline.prices import service as service_mod
from pipeline.prices.base import Listing, PriceInfo, PriceRow, ScrapeBlocked
from pipeline.prices.coolstuffinc import parse_search_results, search_url
from pipeline.prices.http import PoliteClient
from pipeline.prices.links import amazon_search_url
from pipeline.prices.matching import AUTO_ACCEPT, match_score, normalise
from pipeline.prices.miniature_market import MiniatureMarket, parse_sitemap_locs, product_name_from_url, slug_to_name
from pipeline.prices.parsing import money, page_title, parse_product_page
from pipeline.prices.service import PriceService
from pipeline.prices.store import MemoryPriceStore
from recommender.models import Game

# Trimmed from a real Miniature Market product page (2026-12-01).
MM_PAGE = """
<html><head>
<meta property="og:title" content="Catan Starfarers | Board Games | Miniature Market">
<meta property="product:price:amount" content="107.99">
<meta property="product:price:currency" content="USD">
</head><body>
<div class="product-detail-price-container">
  <p class="product-detail-price with-list-price">$107.99</p>
  <span class="product-detail-list-price-wrapper"><span class="list-price-price">$134.99</span></span>
</div>
<div itemprop="offers" itemscope itemtype="https://schema.org/Offer">
  <link itemprop="availability" href="https://schema.org/InStock">
  <meta itemprop="price" content="107.99">
</div>
</body></html>
"""

JSON_LD_PAGE = """
<html><head><title>Wingspan</title>
<script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"Product","name":"Wingspan",
 "offers":{"@type":"Offer","price":"49.95","availability":"https://schema.org/OutOfStock"}}]}
</script></head><body></body></html>
"""


def test_money():
    assert money("$1,234.50") == 1234.5
    assert money("USD 49") == 49.0
    assert money("") is None


def test_parse_miniature_market_page():
    info = parse_product_page(MM_PAGE, regular_price_selectors=(".list-price-price",))
    assert info == PriceInfo(price=107.99, regular_price=134.99, in_stock=True)
    assert page_title(MM_PAGE).split("|")[0].strip() == "Catan Starfarers"


def test_parse_json_ld_page():
    info = parse_product_page(JSON_LD_PAGE)
    assert info.price == 49.95
    assert info.in_stock is False


def test_slug_to_name_drops_sku():
    assert slug_to_name("catan-starfarers-cn3005") == "catan starfarers"
    assert slug_to_name("yucatan-mat-yuc-001") == "yucatan mat yuc"
    assert slug_to_name("7-wonders-asm7w01") == "7 wonders"


def test_parse_gzipped_sitemap():
    xml = (
        b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        b"<url><loc>https://www.miniaturemarket.com/catan-cn3071.html</loc></url>"
        b"<url><loc>https://www.miniaturemarket.com/blog/catan-review</loc></url></urlset>"
    )
    assert parse_sitemap_locs(gzip.compress(xml)) == [
        "https://www.miniaturemarket.com/catan-cn3071.html",
        "https://www.miniaturemarket.com/blog/catan-review",
    ]


def test_product_name_from_both_url_shapes():
    base = "https://www.miniaturemarket.com"
    assert product_name_from_url(f"{base}/catan-starfarers-cn3005.html") == "catan starfarers"
    # New Shopware shape: the SKU is its own segment, so "7" stays in the name.
    assert product_name_from_url(f"{base}/Flip-7-With-a-Vengeance/USOPA172938") == "flip 7 with a vengeance"
    assert product_name_from_url(f"{base}/Pandemic/ZM7101/") == "pandemic"
    # Not products: site sections, a second segment with no SKU, other hosts.
    assert product_name_from_url(f"{base}/blog/catan-review") is None
    assert product_name_from_url(f"{base}/account/ab123") is None
    assert product_name_from_url(f"{base}/Board-Games/Cooperative") is None
    assert product_name_from_url("https://example.com/Pandemic/ZM7101") is None


class _FakeResponse:
    def __init__(self, body: bytes):
        self.content = body
        self.text = body.decode("utf-8", "replace")


class _FakeClient:
    def __init__(self, pages: dict[str, bytes]):
        self.pages = pages

    def get(self, url):
        return _FakeResponse(self.pages[url])


def test_miniature_market_finds_new_shape_base_game():
    base = "https://www.miniaturemarket.com"
    ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    index = f'<sitemapindex {ns}><sitemap><loc>{base}/sitemap/1.xml.gz</loc></sitemap></sitemapindex>'
    urls = "".join(
        f"<url><loc>{base}/{p}</loc></url>"
        for p in ("pandemic-legacy-season-1-zm7170.html", "Pandemic/ZM7101", "Pandemic-On-the-Brink/ZM7111")
    )
    page = MM_PAGE.replace("Catan Starfarers", "Pandemic")
    client = _FakeClient(
        {
            f"{base}/sitemap.xml": index.encode(),
            f"{base}/sitemap/1.xml.gz": gzip.compress(f"<urlset {ns}>{urls}</urlset>".encode()),
            f"{base}/Pandemic/ZM7101": page.encode(),
        }
    )
    listings = MiniatureMarket(client).search(Game(bgg_id=30549, name="Pandemic", min_players=2, max_players=4))
    assert listings[0].url == f"{base}/Pandemic/ZM7101"
    assert listings[0].confidence >= AUTO_ACCEPT


def test_matching_prefers_base_game_over_accessories():
    assert match_score("Catan", "Catan") >= AUTO_ACCEPT
    assert match_score("Catan", "Catan: 5-6 Player Extension") < AUTO_ACCEPT
    assert match_score("Wingspan", "Wingspan Neoprene Playmat") < AUTO_ACCEPT
    assert match_score("The Castles of Burgundy", "Castles of Burgundy") >= AUTO_ACCEPT
    assert normalise("Brass: Birmingham") == "brass birmingham"
    # Real titles seen on Miniature Market, 2026-12-01.
    assert match_score("Codenames", "Codenames (2nd Edition)") >= AUTO_ACCEPT
    assert match_score("Ticket to Ride", "Ticket to Ride Refresh") >= AUTO_ACCEPT
    assert match_score("Catan", "Catan Starfarers") < AUTO_ACCEPT
    assert match_score("Codenames", "Codenames: Duet (Second Edition)") < AUTO_ACCEPT


def test_coolstuffinc_search_parsing():
    html = '<a href="/p/123456" title="Wingspan">Wingspan</a><a href="/p/123456?x=1">dup</a><a href="/other">x</a>'
    assert parse_search_results(html) == [("Wingspan", "https://www.coolstuffinc.com/p/123456")]
    assert "q=Ticket+to+Ride" in search_url("Ticket to Ride")


def test_amazon_is_a_search_link_only():
    assert amazon_search_url("Ticket to Ride") == "https://www.amazon.com/s?k=Ticket+to+Ride+board+game"


# --- robots.txt guard -------------------------------------------------------


class FakeResponse:
    def __init__(self, status=200, text="", content_type="text/plain"):
        self.status_code = status
        self.text = text
        self.content = text.encode()
        self.headers = {"Content-Type": content_type}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, routes):
        self.routes = routes
        self.headers = {}
        self.calls = []

    def get(self, url, timeout=None):
        self.calls.append(url)
        return self.routes.get(url, FakeResponse(404))


ROBOTS = "User-agent: *\nDisallow: /search/\nCrawl-delay: 0\n"


def test_robots_disallow_is_enforced():
    session = FakeSession(
        {
            "https://shop.test/robots.txt": FakeResponse(text=ROBOTS),
            "https://shop.test/p/1.html": FakeResponse(text="ok"),
        }
    )
    client = PoliteClient(user_agent="TestBot", min_delay=0, session=session)
    assert client.get("https://shop.test/p/1.html").text == "ok"
    with pytest.raises(ScrapeBlocked):
        client.get("https://shop.test/search/?q=catan")
    assert "https://shop.test/search/?q=catan" not in session.calls


def test_html_robots_page_blocks_everything():
    session = FakeSession(
        {"https://down.test/robots.txt": FakeResponse(text="<html>Website Outage FAQ</html>", content_type="text/html")}
    )
    client = PoliteClient(user_agent="TestBot", min_delay=0, session=session)
    with pytest.raises(ScrapeBlocked):
        client.get("https://down.test/p/1")
    assert session.calls == ["https://down.test/robots.txt"]


def test_forbidden_answer_raises_blocked():
    session = FakeSession(
        {
            "https://shop.test/robots.txt": FakeResponse(text=ROBOTS),
            "https://shop.test/p/2.html": FakeResponse(status=403),
        }
    )
    client = PoliteClient(user_agent="TestBot", min_delay=0, session=session)
    with pytest.raises(ScrapeBlocked):
        client.get("https://shop.test/p/2.html")


# --- price service ----------------------------------------------------------

GAME = Game(bgg_id=13, name="Catan", min_players=3, max_players=4)


class FakeRetailer:
    def __init__(self, key, price, regular=None, confidence=95.0, blocked=False):
        self.key, self.label = key, key.title()
        self.price, self.regular, self.confidence, self.blocked = price, regular, confidence, blocked
        self.searches = 0

    def search(self, game):
        self.searches += 1
        if self.blocked:
            raise ScrapeBlocked("robots.txt says no")
        return [Listing(self.key, f"https://{self.key}.test/catan", "Catan", self.confidence)]

    def get_price(self, url):
        return PriceInfo(self.price, self.regular, True)


def run_sync(svc: PriceService) -> None:
    svc._pool.shutdown(wait=True)


def test_service_fetches_in_background_then_serves_cache():
    a = FakeRetailer("alpha", 40.0, regular=50.0)  # 20% off: a deal
    b = FakeRetailer("beta", 45.0)
    svc = PriceService(MemoryPriceStore(), [a, b])
    first = svc.prices_for(GAME)
    assert first["refreshing"] is True
    run_sync(svc)
    second = svc.prices_for(GAME)
    assert second["refreshing"] is False
    by = {o["retailer"]: o for o in second["offers"]}
    assert by["alpha"]["price"] == 40.0 and by["alpha"]["is_deal"] and by["alpha"]["is_best"]
    assert not by["beta"]["is_deal"] and not by["beta"]["is_best"]
    assert second["amazon_url"].startswith("https://www.amazon.com/s?k=")
    assert a.searches == 1  # served from cache the second time


def test_low_confidence_match_is_not_shown():
    r = FakeRetailer("alpha", 40.0, confidence=75.0)
    svc = PriceService(MemoryPriceStore(), [r])
    svc.prices_for(GAME)
    run_sync(svc)
    offer = svc.prices_for(GAME)["offers"][0]
    assert offer["status"] == "not_found" and offer["price"] is None


def test_blocked_retailer_reports_blocked_not_error():
    r = FakeRetailer("alpha", 40.0, blocked=True)
    svc = PriceService(MemoryPriceStore(), [r])
    svc.prices_for(GAME)
    run_sync(svc)
    assert svc.prices_for(GAME)["offers"][0]["status"] == "blocked"


def test_stale_price_triggers_refresh(monkeypatch):
    store = MemoryPriceStore()
    old = service_mod.now() - timedelta(hours=25)
    store.save_price(PriceRow(13, "alpha", 30.0, None, True, "https://alpha.test/catan", old))
    r = FakeRetailer("alpha", 35.0)
    svc = PriceService(store, [r])
    first = svc.prices_for(GAME)
    assert first["refreshing"] and first["offers"][0]["price"] == 30.0  # stale value shown meanwhile
    run_sync(svc)
    assert svc.prices_for(GAME)["offers"][0]["price"] == 35.0


def test_disabled_service_never_fetches():
    r = FakeRetailer("alpha", 40.0)
    svc = PriceService(MemoryPriceStore(), [r], enabled=False)
    out = svc.prices_for(GAME)
    assert out["offers"][0]["status"] == "disabled" and r.searches == 0
