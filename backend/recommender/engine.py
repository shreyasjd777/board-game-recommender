"""The recommender: hard filters, mood match, then weighted ranking.

`recommend(games, filters)` returns every game that passes the filters,
best first, each with a score and short "why it matched" reasons.
"""

from __future__ import annotations

from typing import Iterable

from . import config
from .models import Filters, Game, Recommendation


class InvalidFilters(ValueError):
    pass


def validate(filters: Filters) -> None:
    lo, hi = config.PLAYER_COUNT_RANGE
    if not lo <= filters.players <= hi:
        raise InvalidFilters(f"players must be between {lo} and {hi}")
    if filters.mood not in config.MOODS:
        raise InvalidFilters(f"unknown mood {filters.mood!r}")
    if filters.time not in config.TIME_BUCKETS:
        raise InvalidFilters(f"unknown time bucket {filters.time!r}")
    if filters.skill not in config.SKILL_LEVELS:
        raise InvalidFilters(f"unknown skill level {filters.skill!r}")


# --- Step 1: hard filters -------------------------------------------------


def fits_players(game: Game, players: int) -> bool:
    return game.min_players <= players <= game.max_players


def fits_time(game: Game, bucket_key: str) -> bool:
    t = game.play_time
    if t is None:
        return False
    bucket = config.TIME_BUCKETS[bucket_key]
    low, high = bucket["low"], bucket["high"]
    above_low = t > low if low else True
    below_high = t <= high if high is not None else True
    return above_low and below_high


def fits_skill(game: Game, skill_key: str) -> bool:
    if game.weight is None:
        return False
    level = config.SKILL_LEVELS[skill_key]
    if level["min_weight"] is not None and game.weight < level["min_weight"]:
        return False
    if level["max_weight"] is not None and game.weight > level["max_weight"]:
        return False
    return True


def passes_filters(game: Game, filters: Filters) -> bool:
    return (
        fits_players(game, filters.players)
        and fits_time(game, filters.time)
        and fits_skill(game, filters.skill)
    )


# --- Step 2: mood match ---------------------------------------------------


def _norm(name: str) -> str:
    return " ".join(name.lower().replace("/", " / ").split())


def _has_any(have: Iterable[str], wanted: Iterable[str]) -> list[str]:
    have_norm = {_norm(h): h for h in have}
    return [have_norm[_norm(w)] for w in wanted if _norm(w) in have_norm]


def _signal_hit(game: Game, signal: dict) -> str | None:
    """Return a short reason if the game has this signal, else None."""
    kind = signal["kind"]
    if kind in ("any_mechanic", "any_category"):
        tags = game.mechanics if kind == "any_mechanic" else game.categories
        hits = _has_any(tags, signal["names"])
        if not hits:
            return None
        return signal.get("reason") or hits[0]
    if kind == "no_mechanic":
        return None if _has_any(game.mechanics, signal["names"]) else signal["reason"]
    if kind == "max_weight":
        ok = game.weight is not None and game.weight < signal["value"]
        return signal["reason"] if ok else None
    if kind == "min_weight":
        ok = game.weight is not None and game.weight >= signal["value"]
        return signal["reason"] if ok else None
    if kind == "min_max_players":
        return signal["reason"] if game.max_players >= signal["value"] else None
    raise ValueError(f"unknown signal kind {kind!r}")


def mood_match(game: Game, mood_key: str) -> tuple[float, list[str]]:
    """Score 0..1 for how many of the mood's signals the game has, plus the hits."""
    mood = config.MOODS[mood_key]
    hits = [r for r in (_signal_hit(game, s) for s in mood["signals"]) if r]
    return min(1.0, len(hits) / mood["full_score_at"]), hits


# --- Step 3: ranking ------------------------------------------------------


def rating_score(game: Game) -> float:
    if game.bayes_rating is None:
        return 0.0
    lo, hi = config.BAYES_RATING_SCALE
    return max(0.0, min(1.0, (game.bayes_rating - lo) / (hi - lo)))


def best_at(game: Game, players: int) -> bool:
    return players in game.best_players


def score_game(game: Game, filters: Filters) -> Recommendation:
    mood_score, mood_hits = mood_match(game, filters.mood)
    is_best = best_at(game, filters.players)
    w = config.WEIGHTS
    score = (
        w["mood"] * mood_score
        + w["rating"] * rating_score(game)
        + w["best_player_count"] * (1.0 if is_best else 0.0)
    )
    return Recommendation(
        game=game,
        score=round(score, 4),
        mood_score=round(mood_score, 4),
        reasons=build_reasons(game, filters, mood_hits, is_best),
    )


def build_reasons(game: Game, filters: Filters, mood_hits: list[str], is_best: bool) -> list[str]:
    mood_label = config.MOODS[filters.mood]["label"]
    reasons = []
    if mood_hits:
        reasons.append(f"{mood_label}: {', '.join(mood_hits)}")
    else:
        reasons.append(f"Few {mood_label.lower()} signals, but fits your other picks")
    if is_best:
        reasons.append(f"Players rate it best at {filters.players}")
    if game.bayes_rating is not None and game.bayes_rating >= 7.5:
        reasons.append("Highly rated on BGG")
    return reasons


def recommend(games: Iterable[Game], filters: Filters) -> list[Recommendation]:
    """Every game that passes the hard filters, best first."""
    validate(filters)
    results = [score_game(g, filters) for g in games if passes_filters(g, filters)]
    # Ties fall back to BGG rank, then name, so order is stable.
    results.sort(key=lambda r: (-r.score, r.game.bgg_rank or 10**9, r.game.name))
    return results


def explain(game: Game, filters: Filters) -> Recommendation:
    """Score one game against filters without dropping it (for the game page)."""
    validate(filters)
    return score_game(game, filters)
