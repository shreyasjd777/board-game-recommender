"""Fuzzy-match retailer product names to BGG games with rapidfuzz.

Retailers name editions differently ("Catan: 5-6 Player Extension",
"Wingspan (2nd Edition)"), so a plain string ratio is not enough. We
normalise both names, score them, and subtract points for accessory or
expansion words the game's own name does not contain.
"""

from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

# A match at or above this is shown without a hand check.
AUTO_ACCEPT = 88.0
# Below this we do not even store the candidate.
MIN_CANDIDATE = 70.0

NOISE_WORDS = {
    "board", "game", "games", "the", "a", "an", "edition", "ed", "english",
    "boardgame", "new", "version",
    # Reprint wording that does not change which game it is.
    "second", "2nd", "third", "3rd", "revised", "refresh", "reprint",
}
ACCESSORY_WORDS = {
    "expansion", "extension", "insert", "organizer", "sleeves", "sleeve", "mat",
    "playmat", "promo", "promos", "pack", "upgrade", "coins", "tokens", "token",
    "miniatures", "minis", "scenario", "scenarios", "storage", "box", "dice",
    "deluxe", "kit", "accessory", "accessories", "neoprene", "metal", "realistic",
    "resources", "legacy", "add", "module", "bundle", "set",
}
ACCESSORY_PENALTY = 15.0


def normalise(name: str) -> str:
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = name.lower().replace("&", " and ")
    name = re.sub(r"[^a-z0-9]+", " ", name)
    words = [w for w in name.split() if w not in NOISE_WORDS]
    return " ".join(words)


def match_score(game_name: str, candidate: str) -> float:
    g, c = normalise(game_name), normalise(candidate)
    if not g or not c:
        return 0.0
    score = float(fuzz.token_sort_ratio(g, c))
    game_words = set(g.split())
    extra = [w for w in c.split() if w in ACCESSORY_WORDS and w not in game_words]
    score -= ACCESSORY_PENALTY * min(len(extra), 2)
    return max(0.0, score)


def best_matches(game_name: str, candidates: list[tuple[str, str]], limit: int = 3) -> list[tuple[str, str, float]]:
    """candidates: (title, url). Returns (title, url, score) at or above MIN_CANDIDATE, best first."""
    scored = [(t, u, match_score(game_name, t)) for t, u in candidates]
    scored = [s for s in scored if s[2] >= MIN_CANDIDATE]
    scored.sort(key=lambda s: -s[2])
    return scored[:limit]
