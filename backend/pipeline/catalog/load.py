"""Write merged catalog rows to Postgres or to a JSON file."""

from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

GAME_COLUMNS = (
    "bgg_id", "name", "year", "min_players", "max_players", "best_players",
    "min_time", "max_time", "weight", "avg_rating", "bayes_rating", "bgg_rank",
    "num_ratings", "image_url", "description",
)

UPSERT_GAME = (
    f"insert into games ({', '.join(GAME_COLUMNS)}, updated_at) values ("
    + ", ".join(f":{c}" for c in GAME_COLUMNS)
    + ", now()) on conflict (bgg_id) do update set "
    + ", ".join(f"{c} = excluded.{c}" for c in GAME_COLUMNS if c != "bgg_id")
    + ", updated_at = now()"
)


def tag_rows(games: list[dict]) -> list[dict]:
    rows = []
    for g in games:
        for kind, key in (("mechanic", "mechanics"), ("category", "categories")):
            for name in dict.fromkeys(g.get(key) or ()):
                rows.append({"bgg_id": g["bgg_id"], "tag_type": kind, "tag_name": name})
    return rows


def write_json(games: list[dict], path: str | Path, note: str) -> None:
    """Same shape as data/sample_games.json. A path ending in .gz is gzipped."""
    payload = {
        "_note": note,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "games": games,
    }
    path = Path(path)
    if path.suffix == ".gz":
        # mtime=0 keeps the file byte-identical across runs with the same data.
        with gzip.GzipFile(path, "wb", mtime=0) as f:
            f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1))


def read_json(path: str | Path) -> list[dict]:
    path = Path(path)
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    data = json.loads(raw)
    return data["games"] if isinstance(data, dict) else data


def write_postgres(games: list[dict], database_url: str, prune: bool = False) -> dict:
    """Upsert games and replace their tags in one transaction.

    With `prune`, games no longer in the catalog are deleted too (their
    retailer listings and prices go with them, by cascade). Without it they
    stay, which is the safe default for a partial or experimental import.
    """
    from sqlalchemy import create_engine, text

    from db.repository import sqlalchemy_url

    ids = [g["bgg_id"] for g in games]
    engine = create_engine(sqlalchemy_url(database_url))
    pruned = 0
    with engine.begin() as conn:
        conn.execute(text(UPSERT_GAME), [{c: g.get(c) for c in GAME_COLUMNS} for g in games])
        conn.execute(
            text("delete from game_tags where bgg_id = any(:ids)"), {"ids": ids}
        )
        tags = tag_rows(games)
        if tags:
            conn.execute(
                text(
                    "insert into game_tags (bgg_id, tag_type, tag_name)"
                    " values (:bgg_id, :tag_type, :tag_name) on conflict do nothing"
                ),
                tags,
            )
        if prune:
            pruned = conn.execute(
                text("delete from games where not (bgg_id = any(:ids))"), {"ids": ids}
            ).rowcount
    engine.dispose()
    return {"games": len(games), "tags": len(tags), "pruned": pruned}
