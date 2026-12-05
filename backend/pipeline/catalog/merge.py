"""Join a ranks source and a details source into `games` rows."""

from __future__ import annotations

from .base import DetailSource, GameDetails, ImportReport, RankEntry, RankSource

DEFAULT_LIMIT = 5000
SMALLINT_MAX = 32767  # a few BGG games list play times longer than smallint allows


def _round(v: float | None, places: int = 2) -> float | None:
    return None if v is None else round(float(v), places)


def _clamp_minutes(v: int | None) -> int | None:
    return None if v is None else min(v, SMALLINT_MAX)


def merge_game(rank: RankEntry, d: GameDetails) -> dict:
    """One game in the shape of `Game.from_dict` (and of sample_games.json).

    The ranks source is fresher, so its name, year, rank and rating numbers win;
    the details source supplies everything else.
    """
    min_p, max_p = d.min_players, d.max_players or d.min_players
    if min_p and max_p and min_p > max_p:
        min_p, max_p = max_p, min_p
    min_t, max_t = _clamp_minutes(d.min_time), _clamp_minutes(d.max_time)
    if min_t and max_t and min_t > max_t:
        min_t, max_t = max_t, min_t
    weight = d.weight if d.weight is not None and 0 < d.weight <= 5 else None
    return {
        "bgg_id": rank.bgg_id,
        "name": rank.name or d.name,
        "year": rank.year or d.year,
        "min_players": min_p,
        "max_players": max_p,
        "best_players": [p for p in d.best_players if min_p <= p <= max_p],
        "min_time": min_t,
        "max_time": max_t,
        "weight": _round(weight),
        "avg_rating": _round(rank.avg_rating if rank.avg_rating is not None else d.avg_rating),
        "bayes_rating": _round(rank.bayes_rating if rank.bayes_rating is not None else d.bayes_rating),
        "bgg_rank": rank.rank,
        "num_ratings": rank.num_ratings or d.num_ratings or 0,
        "image_url": d.image_url,
        "description": d.description,
        "mechanics": list(dict.fromkeys(d.mechanics)),
        "categories": list(dict.fromkeys(d.categories)),
    }


def build_catalog(
    ranks: RankSource, details: DetailSource, limit: int = DEFAULT_LIMIT
) -> tuple[list[dict], ImportReport]:
    """The top `limit` ranked games that have details, best rank first.

    Games the details source doesn't know (usually ones newer than a Kaggle
    snapshot) are skipped and listed in the report, and the next ranked games
    fill their places, so the catalog still reaches `limit` games.
    """
    ranked = ranks.ranked_games()
    found = details.details(e.bgg_id for e in ranked)
    report = ImportReport()
    games: list[dict] = []
    for entry in ranked:
        if len(games) >= limit:
            break
        d = found.get(entry.bgg_id)
        if d is None:
            report.skipped_no_details.append(entry)
            continue
        if not d.min_players and not d.max_players:
            report.skipped_incomplete.append(entry)
            continue
        game = merge_game(entry, d)
        games.append(game)
        report.missing_weight += game["weight"] is None
        report.missing_time += game["max_time"] is None
        report.missing_tags += not (game["mechanics"] or game["categories"])
    report.loaded = len(games)
    return games, report
