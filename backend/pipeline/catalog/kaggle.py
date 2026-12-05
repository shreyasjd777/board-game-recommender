"""Detail source: a public Kaggle BoardGameGeek dataset (no API needed).

Two common layouts are read, detected from the CSV header:

1. "games_detailed_info.csv" (kaggle.com/datasets/jvanelteren/boardgamegeek-reviews):
   one row per game with minplayers, maxplayers, minplaytime, maxplaytime,
   playingtime, averageweight, boardgamecategory and boardgamemechanic (as
   Python-style lists), image, description and the best-player-count poll.
2. "games.csv" plus one-hot "mechanics.csv", "themes.csv" and
   "subcategories.csv" in the same folder
   (kaggle.com/datasets/threnjen/board-games-database-from-boardgamegeek).

Pass the CSV file (or, for layout 2, its folder). The dataset is a snapshot,
so its ranks and ratings are older than the BGG dump's; the merge prefers the
dump's numbers and only takes details from here.
"""

from __future__ import annotations

import ast
import html
import re
from pathlib import Path
from typing import Iterable

from .base import GameDetails, RankEntry, open_csv, pick, to_float, to_int

DESCRIPTION_MAX_CHARS = 1200


def clean_description(raw: str | None) -> str | None:
    if not raw:
        return None
    text = html.unescape(html.unescape(raw))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= DESCRIPTION_MAX_CHARS:
        return text or None
    cut = text[:DESCRIPTION_MAX_CHARS]
    end = cut.rfind(". ")
    return (cut[: end + 1] if end > DESCRIPTION_MAX_CHARS // 2 else cut.rstrip() + "…")


def parse_list(raw: str | None) -> tuple[str, ...]:
    """"['Economic', 'Negotiation']" -> ("Economic", "Negotiation"). Also takes a, b, c."""
    if not raw:
        return ()
    raw = raw.strip()
    if raw.startswith("["):
        try:
            value = ast.literal_eval(raw)
            return tuple(str(v).strip() for v in value if str(v).strip())
        except (ValueError, SyntaxError):
            raw = raw.strip("[]")
    return tuple(p.strip().strip("'\"") for p in raw.split(",") if p.strip().strip("'\""))


def parse_best_players(raw: str | None, max_players: int | None) -> tuple[int, ...]:
    """Player counts where "Best" got the most votes in BGG's suggested_numplayers poll."""
    if not raw or not raw.strip().startswith("["):
        return ()
    try:
        poll = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return ()
    best: list[int] = []
    for entry in poll if isinstance(poll, list) else []:
        if not isinstance(entry, dict):
            continue
        count = to_int(str(entry.get("@numplayers", "")).rstrip("+"))
        if not count or str(entry.get("@numplayers", "")).endswith("+"):
            continue
        if max_players and count > max_players:
            continue
        votes = {}
        results = entry.get("result") or []
        for r in results if isinstance(results, list) else [results]:
            if isinstance(r, dict):
                votes[r.get("@value")] = to_int(str(r.get("@numvotes", "0"))) or 0
        b = votes.get("Best", 0)
        if b > 0 and b >= votes.get("Recommended", 0) and b > votes.get("Not Recommended", 0):
            best.append(count)
    return tuple(sorted(best))


def _positive(v: int | None) -> int | None:
    return v if v and v > 0 else None


def _rank_value(row: dict[str, str]) -> int | None:
    v = pick(row, "Board Game Rank", "Rank:boardgame", "rank")
    return to_int(v) if v and v.replace(".", "").isdigit() else None


class KaggleDetails:
    """DetailSource (and fallback RankSource) over a Kaggle BGG CSV."""

    def __init__(self, path: str | Path):
        path = Path(path)
        if path.is_dir():
            for name in ("games_detailed_info.csv", "games.csv"):
                if (path / name).exists():
                    path = path / name
                    break
            else:
                matches = sorted(path.glob("games_detailed_info*.csv"))
                if not matches:
                    raise ValueError(f"No games_detailed_info*.csv or games.csv in {path}")
                path = matches[-1]
        self.path = path
        self._by_id: dict[int, GameDetails] = {}
        self._load()

    # --- loading -----------------------------------------------------------

    def _load(self) -> None:
        rows = open_csv(self.path)
        first = next(rows, None)
        if first is None:
            raise ValueError(f"{self.path} is empty")
        header = {k.strip().lower() for k in first if k}
        if "bggid" in header and "gameweight" in header:
            parse = self._parse_threnjen
            self._tags = self._read_threnjen_tags()
        elif "id" in header and ("averageweight" in header or "boardgamemechanic" in header):
            parse = self._parse_detailed_info
        else:
            raise ValueError(
                f"Unrecognised Kaggle layout in {self.path.name}. Expected games_detailed_info.csv"
                " (columns id, minplayers, averageweight, boardgamemechanic...) or games.csv"
                " (columns BGGId, GameWeight...)."
            )
        for row in [first, *rows]:
            d = parse(row)
            if d and d.bgg_id not in self._by_id:
                self._by_id[d.bgg_id] = d

    def _parse_detailed_info(self, row: dict[str, str]) -> GameDetails | None:
        bgg_id = to_int(pick(row, "id"))
        if not bgg_id:
            return None
        min_p = _positive(to_int(pick(row, "minplayers")))
        max_p = _positive(to_int(pick(row, "maxplayers")))
        play = _positive(to_int(pick(row, "playingtime")))
        min_t = _positive(to_int(pick(row, "minplaytime"))) or play
        max_t = play or _positive(to_int(pick(row, "maxplaytime"))) or min_t
        weight = to_float(pick(row, "averageweight"))
        return GameDetails(
            bgg_id=bgg_id,
            name=pick(row, "primary", "name"),
            year=_positive(to_int(pick(row, "yearpublished"))),
            min_players=min_p,
            max_players=max_p,
            best_players=parse_best_players(pick(row, "suggested_num_players"), max_p),
            min_time=min_t,
            max_time=max_t,
            weight=weight if weight and weight > 0 else None,
            avg_rating=to_float(pick(row, "average")),
            bayes_rating=to_float(pick(row, "bayesaverage")),
            bgg_rank=_rank_value(row),
            num_ratings=to_int(pick(row, "usersrated")),
            image_url=pick(row, "image", "thumbnail"),
            description=clean_description(pick(row, "description")),
            mechanics=parse_list(pick(row, "boardgamemechanic")),
            categories=parse_list(pick(row, "boardgamecategory")),
            is_expansion=pick(row, "type") == "boardgameexpansion",
        )

    def _read_threnjen_tags(self) -> dict[str, dict[int, list[str]]]:
        """One-hot files: mechanics.csv -> mechanics; themes + subcategories -> categories."""
        tags: dict[str, dict[int, list[str]]] = {"mechanic": {}, "category": {}}
        folder = self.path.parent
        for filename, kind in (
            ("mechanics.csv", "mechanic"),
            ("themes.csv", "category"),
            ("subcategories.csv", "category"),
        ):
            f = folder / filename
            if not f.exists():
                continue
            for row in open_csv(f):
                bgg_id = to_int(pick(row, "BGGId"))
                if not bgg_id:
                    continue
                names = [
                    k.strip()
                    for k, v in row.items()
                    if k and k.strip().lower() != "bggid" and str(v).strip() in ("1", "1.0")
                ]
                tags[kind].setdefault(bgg_id, []).extend(names)
        return tags

    def _parse_threnjen(self, row: dict[str, str]) -> GameDetails | None:
        bgg_id = to_int(pick(row, "BGGId"))
        if not bgg_id:
            return None
        max_p = _positive(to_int(pick(row, "MaxPlayers")))
        play = _positive(to_int(pick(row, "MfgPlaytime")))
        com_min = _positive(to_int(pick(row, "ComMinPlaytime")))
        best = _positive(to_int(pick(row, "BestPlayers")))
        weight = to_float(pick(row, "GameWeight"))
        return GameDetails(
            bgg_id=bgg_id,
            name=pick(row, "Name"),
            year=_positive(to_int(pick(row, "YearPublished"))),
            min_players=_positive(to_int(pick(row, "MinPlayers"))),
            max_players=max_p,
            best_players=(best,) if best and (not max_p or best <= max_p) else (),
            min_time=com_min if com_min and play and com_min <= play else play or com_min,
            max_time=play or _positive(to_int(pick(row, "ComMaxPlaytime"))),
            weight=weight if weight and weight > 0 else None,
            avg_rating=to_float(pick(row, "AvgRating")),
            bayes_rating=to_float(pick(row, "BayesAvgRating")),
            bgg_rank=_rank_value(row),
            num_ratings=to_int(pick(row, "NumUserRatings")),
            image_url=pick(row, "ImagePath"),
            description=clean_description(pick(row, "Description")),
            mechanics=tuple(self._tags["mechanic"].get(bgg_id, ())),
            categories=tuple(dict.fromkeys(self._tags["category"].get(bgg_id, ()))),
        )

    # --- DetailSource / RankSource ----------------------------------------

    def details(self, bgg_ids: Iterable[int]) -> dict[int, GameDetails]:
        return {i: self._by_id[i] for i in bgg_ids if i in self._by_id}

    def ranked_games(self) -> list[RankEntry]:
        """Fallback when no BGG dump is at hand: the dataset's own (older) ranks."""
        entries = [
            RankEntry(
                bgg_id=d.bgg_id,
                name=d.name or f"BGG {d.bgg_id}",
                rank=d.bgg_rank,
                year=d.year,
                avg_rating=d.avg_rating,
                bayes_rating=d.bayes_rating,
                num_ratings=d.num_ratings or 0,
            )
            for d in self._by_id.values()
            if d.bgg_rank and d.bgg_rank > 0 and not d.is_expansion
        ]
        return sorted(entries, key=lambda e: e.rank)

    def __len__(self) -> int:
        return len(self._by_id)
