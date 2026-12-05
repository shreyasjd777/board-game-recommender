"""Where games come from: the sample JSON file now, Supabase Postgres later.

Searches never call BGG. They read the catalog through one of these
repositories, which keep all games in memory (5,000 rows is small).
"""

from __future__ import annotations

import gzip
import json
import threading
import time
from pathlib import Path
from typing import Protocol

from recommender.models import Game


class GameRepository(Protocol):
    def all_games(self) -> list[Game]: ...

    def get(self, bgg_id: int) -> Game | None: ...


class JsonGameRepository:
    def __init__(self, path: Path):
        path = Path(path)
        raw = path.read_bytes()
        data = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
        rows = data["games"] if isinstance(data, dict) else data
        self._games = [Game.from_dict(r) for r in rows]
        self._by_id = {g.bgg_id: g for g in self._games}

    def all_games(self) -> list[Game]:
        return self._games

    def get(self, bgg_id: int) -> Game | None:
        return self._by_id.get(bgg_id)


def sqlalchemy_url(database_url: str) -> str:
    """Supabase gives `postgresql://...`; SQLAlchemy needs the psycopg 3 driver named."""
    for prefix in ("postgresql://", "postgres://"):
        if database_url.startswith(prefix):
            return "postgresql+psycopg://" + database_url[len(prefix):]
    return database_url


class PostgresGameRepository:
    """Loads `games` and `game_tags` into memory and reloads them hourly."""

    RELOAD_SECONDS = 3600

    def __init__(self, database_url: str):
        from sqlalchemy import create_engine

        self._engine = create_engine(sqlalchemy_url(database_url), pool_pre_ping=True)
        self._lock = threading.Lock()
        self._loaded_at = 0.0
        self._games: list[Game] = []
        self._by_id: dict[int, Game] = {}

    @property
    def engine(self):
        return self._engine

    def _load(self) -> None:
        from sqlalchemy import text

        with self._engine.connect() as conn:
            tags: dict[int, dict[str, list[str]]] = {}
            for bgg_id, tag_type, tag_name in conn.execute(
                text("select bgg_id, tag_type, tag_name from game_tags")
            ):
                tags.setdefault(bgg_id, {"mechanic": [], "category": []})[tag_type].append(tag_name)
            games = []
            for row in conn.execute(text("select * from games")).mappings():
                d = dict(row)
                t = tags.get(d["bgg_id"], {})
                d["mechanics"] = t.get("mechanic", [])
                d["categories"] = t.get("category", [])
                games.append(Game.from_dict(d))
        self._games = games
        self._by_id = {g.bgg_id: g for g in games}
        self._loaded_at = time.monotonic()

    def _ensure_loaded(self) -> None:
        if time.monotonic() - self._loaded_at < self.RELOAD_SECONDS and self._games:
            return
        with self._lock:
            if time.monotonic() - self._loaded_at >= self.RELOAD_SECONDS or not self._games:
                self._load()

    def all_games(self) -> list[Game]:
        self._ensure_loaded()
        return self._games

    def get(self, bgg_id: int) -> Game | None:
        self._ensure_loaded()
        return self._by_id.get(bgg_id)
