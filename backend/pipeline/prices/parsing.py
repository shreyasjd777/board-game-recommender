"""Read price, regular price and stock from a product page.

Uses the structured data most shops publish for search engines, in this
order: Open Graph product meta tags, schema.org microdata, JSON-LD.
Retailer modules can pass extra CSS selectors for the regular price.
"""

from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from .base import PriceInfo

_MONEY = re.compile(r"(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")


def money(text: str | None) -> float | None:
    if not text:
        return None
    m = _MONEY.search(text.replace("\xa0", " "))
    return float(m.group(1).replace(",", "")) if m else None


def _availability(value: str | None) -> bool | None:
    if not value:
        return None
    v = value.lower()
    if "instock" in v or "in stock" in v or "limitedavailability" in v:
        return True
    if "outofstock" in v or "out of stock" in v or "soldout" in v or "discontinued" in v or "preorder" in v:
        return False
    return None


def _json_ld_offer(soup: BeautifulSoup) -> dict | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if node.get("@type") in ("Product", ["Product"]) and node.get("offers"):
                    offers = node["offers"]
                    return offers[0] if isinstance(offers, list) else offers
                stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
            elif isinstance(node, list):
                stack.extend(node)
    return None


def page_title(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    og = soup.find("meta", property="og:title")
    if og and og.get("content"):
        return og["content"].strip()
    return soup.title.get_text(strip=True) if soup.title else ""


def parse_product_page(html: str, regular_price_selectors: tuple[str, ...] = ()) -> PriceInfo:
    soup = BeautifulSoup(html, "html.parser")

    price = None
    meta = soup.find("meta", property="product:price:amount")
    if meta:
        price = money(meta.get("content"))
    if price is None:
        el = soup.find(attrs={"itemprop": "price"})
        if el:
            price = money(el.get("content") or el.get_text())

    availability = None
    el = soup.find(attrs={"itemprop": "availability"})
    if el:
        availability = _availability(el.get("content") or el.get("href") or el.get_text())
    if availability is None:
        meta = soup.find("meta", property="product:availability") or soup.find("meta", property="og:availability")
        if meta:
            availability = _availability(meta.get("content"))

    offer = _json_ld_offer(soup)
    if offer:
        if price is None:
            price = money(str(offer.get("price") or offer.get("lowPrice") or ""))
        if availability is None:
            availability = _availability(str(offer.get("availability") or ""))

    regular = None
    for sel in regular_price_selectors:
        el = soup.select_one(sel)
        if el:
            regular = money(el.get("content") or el.get_text())
            if regular:
                break
    if regular is None:
        meta = soup.find("meta", property="product:original_price:amount")
        if meta:
            regular = money(meta.get("content"))
    if regular is not None and price is not None and regular < price:
        regular = None  # a "regular" price below the sale price is noise

    return PriceInfo(price=price, regular_price=regular, in_stock=availability)
