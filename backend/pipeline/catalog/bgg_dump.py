"""Ranks source: BGG's official ranked-games data dump.

Download it while logged in to BGG at https://boardgamegeek.com/data_dumps/bg_ranks
(a zip holding `boardgames_ranks.csv`). Columns: id, name, yearpublished, rank,
bayesaverage, average, usersrated, is_expansion, then one rank per subdomain.
It has no player counts, times, weights or mechanics; those come from a
DetailSource. Pass the .zip or the extracted .csv.
"""

from __future__ import annotations

from pathlib import Path

from .base import RankEntry, open_csv, pick, to_float, to_int


class BggRanksDump:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def ranked_games(self) -> list[RankEntry]:
        entries: list[RankEntry] = []
        seen: set[int] = set()
        for row in open_csv(self.path, member="boardgames_ranks.csv"):
            bgg_id = to_int(pick(row, "id", "bgg_id", "objectid"))
            rank = to_int(pick(row, "rank", "boardgame_rank"))
            # Unranked games have rank 0; expansions are never ranked, but skip them anyway.
            if not bgg_id or not rank or rank <= 0 or bgg_id in seen:
                continue
            if pick(row, "is_expansion") in ("1", "true", "True"):
                continue
            seen.add(bgg_id)
            year = to_int(pick(row, "yearpublished", "year"))
            entries.append(
                RankEntry(
                    bgg_id=bgg_id,
                    name=pick(row, "name") or f"BGG {bgg_id}",
                    rank=rank,
                    year=year or None,
                    avg_rating=to_float(pick(row, "average", "avg_rating")),
                    bayes_rating=to_float(pick(row, "bayesaverage", "bayes_rating")),
                    num_ratings=to_int(pick(row, "usersrated", "num_ratings")) or 0,
                )
            )
        if not entries:
            raise ValueError(f"No ranked games found in {self.path}; is it boardgames_ranks.csv?")
        entries.sort(key=lambda e: e.rank)
        return entries
