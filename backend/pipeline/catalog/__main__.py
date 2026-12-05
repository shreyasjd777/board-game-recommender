"""Import the top-5,000 catalog without the BGG XML API.

    cd backend
    python -m pipeline.catalog \
        --ranks ~/Downloads/boardgames_ranks.zip \
        --details ~/Downloads/games_detailed_info.csv \
        --out data/catalog.json          # check the result first
    python -m pipeline.catalog --ranks ... --details ...   # then write to DATABASE_URL

--ranks is BGG's ranked-games dump (fresh ranks and ratings); --details is a
Kaggle BGG dataset (player counts, times, weight, mechanics, categories).
Without --ranks, the Kaggle file's own older ranks are used.
"""

from __future__ import annotations

import argparse
import sys

from .base import DetailSource, RankSource
from .bgg_dump import BggRanksDump
from .kaggle import KaggleDetails
from .load import read_json, write_json, write_postgres
from .merge import DEFAULT_LIMIT, build_catalog


def make_detail_source(kind: str, path: str | None) -> DetailSource:
    # Add "bgg-api" here once API access arrives: a class with the same
    # details(ids) method, fetching /thing in batches. Nothing else changes.
    if kind == "kaggle":
        if not path:
            raise SystemExit("--details is required for the kaggle source")
        return KaggleDetails(path)
    raise SystemExit(f"Unknown details source: {kind}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m pipeline.catalog", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ranks", help="BGG ranks dump: boardgames_ranks.csv or the downloaded .zip")
    p.add_argument("--details", help="Kaggle CSV (games_detailed_info.csv or games.csv) or its folder")
    p.add_argument("--details-source", default="kaggle", choices=["kaggle"])
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    p.add_argument("--out", help="Write JSON here instead of the database")
    p.add_argument("--database-url", help="Defaults to DATABASE_URL from the environment")
    p.add_argument("--from-json", help="Load a catalog JSON (.json or .json.gz) built earlier with --out")
    p.add_argument("--prune", action="store_true",
                   help="Delete games that are no longer in the top list (and their prices)")
    args = p.parse_args(argv)

    if args.from_json:
        games = read_json(args.from_json)
        print(f"Read {len(games)} games from {args.from_json}")
        return _write_db(games, args)

    details = make_detail_source(args.details_source, args.details)
    ranks: RankSource
    if args.ranks:
        ranks = BggRanksDump(args.ranks)
    elif isinstance(details, KaggleDetails):
        print("No --ranks given: using the Kaggle snapshot's own (older) ranks.", file=sys.stderr)
        ranks = details
    else:
        raise SystemExit("--ranks is required")

    games, report = build_catalog(ranks, details, args.limit)
    print(report.summary())
    if not games:
        print("Nothing to write.", file=sys.stderr)
        return 1

    if args.out:
        source = "BGG ranks dump + Kaggle details" if args.ranks else "Kaggle dataset"
        write_json(games, args.out, f"Top {len(games)} BGG games from the {source}.")
        print(f"Wrote {args.out}")
        return 0
    return _write_db(games, args)


def _write_db(games: list[dict], args: argparse.Namespace) -> int:
    import settings

    url = args.database_url or settings.DATABASE_URL
    if not url:
        raise SystemExit("Set DATABASE_URL (or pass --database-url or --out)")
    result = write_postgres(games, url, prune=args.prune)
    print(f"Database: {result['games']} games, {result['tags']} tags, {result['pruned']} pruned")
    return 0


if __name__ == "__main__":
    sys.exit(main())
