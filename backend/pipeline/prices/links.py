"""Outbound links that need no scraping."""

from urllib.parse import quote_plus


def amazon_search_url(game_name: str) -> str:
    """Amazon gets a search link only: no price, no scraping."""
    return f"https://www.amazon.com/s?k={quote_plus(game_name + ' board game')}"


def bgg_url(bgg_id: int) -> str:
    return f"https://boardgamegeek.com/boardgame/{bgg_id}"
