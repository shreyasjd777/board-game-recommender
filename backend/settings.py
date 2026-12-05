"""Settings read from environment variables. Real values live in a local
`.env` (never committed) or in the hosting dashboard; see `.env.example`."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# Postgres connection string from Supabase. Empty means "use the sample data".
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

SAMPLE_GAMES_PATH = Path(os.getenv("SAMPLE_GAMES_PATH", BACKEND_DIR / "data" / "sample_games.json"))

# Comma-separated list of origins allowed to call the API from a browser.
# A trailing slash is dropped, since browsers send the origin without one and
# "https://x.vercel.app/" would otherwise never match.
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]

# --- Price scraping -------------------------------------------------------

ENABLE_SCRAPERS = _bool("ENABLE_SCRAPERS", True)

# Identify the scraper honestly. Add a contact URL in the deployed env, e.g.
# "BoardGameRecommenderBot/0.1 (+https://your-site.example/about)".
SCRAPER_USER_AGENT = os.getenv("SCRAPER_USER_AGENT", "BoardGameRecommenderBot/0.1")

# Minimum gap between two requests to the same site. A site's robots.txt
# Crawl-delay wins when it is longer.
SCRAPER_MIN_DELAY_SECONDS = float(os.getenv("SCRAPER_MIN_DELAY_SECONDS", "5"))

SCRAPER_TIMEOUT_SECONDS = float(os.getenv("SCRAPER_TIMEOUT_SECONDS", "15"))

# How long a fetched price (or a "not sold here" result) stays fresh.
PRICE_CACHE_HOURS = float(os.getenv("PRICE_CACHE_HOURS", "24"))
