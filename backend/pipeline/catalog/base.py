"""Shared types for catalog sources."""

from __future__ import annotations

import csv
import io
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator, Protocol


@dataclass(frozen=True)
class RankEntry:
    """One row of a ranks source: identity, order and fresh rating numbers."""

    bgg_id: int
    name: str
    rank: int
    year: int | None = None
    avg_rating: float | None = None
    bayes_rating: float | None = None
    num_ratings: int = 0


@dataclass
class GameDetails:
    """Detail fields for one game. Any field may be missing (None / empty)."""

    bgg_id: int
    name: str | None = None
    year: int | None = None
    min_players: int | None = None
    max_players: int | None = None
    best_players: tuple[int, ...] = ()
    min_time: int | None = None
    max_time: int | None = None
    weight: float | None = None
    avg_rating: float | None = None
    bayes_rating: float | None = None
    bgg_rank: int | None = None
    num_ratings: int | None = None
    image_url: str | None = None
    description: str | None = None
    mechanics: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    is_expansion: bool = False


class RankSource(Protocol):
    def ranked_games(self) -> list[RankEntry]:
        """Ranked base games, best rank first."""
        ...


class DetailSource(Protocol):
    def details(self, bgg_ids: Iterable[int]) -> dict[int, GameDetails]:
        """Details for as many of the given ids as the source knows."""
        ...


@dataclass
class ImportReport:
    loaded: int = 0
    skipped_no_details: list[RankEntry] = field(default_factory=list)
    skipped_incomplete: list[RankEntry] = field(default_factory=list)
    missing_weight: int = 0
    missing_time: int = 0
    missing_tags: int = 0

    def summary(self) -> str:
        lines = [f"Games loaded: {self.loaded}"]
        if self.skipped_no_details:
            top = ", ".join(f"#{e.rank} {e.name}" for e in self.skipped_no_details[:10])
            lines.append(
                f"Skipped, not in the details source: {len(self.skipped_no_details)}"
                f" (highest ranked: {top})"
            )
        if self.skipped_incomplete:
            lines.append(f"Skipped, no player count: {len(self.skipped_incomplete)}")
        lines.append(
            f"Loaded but missing weight: {self.missing_weight}, play time: {self.missing_time},"
            f" mechanics and categories: {self.missing_tags}"
        )
        return "\n".join(lines)


# --- CSV helpers -----------------------------------------------------------

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))  # descriptions can be long


def open_csv(path: str | Path, member: str | None = None) -> Iterator[dict[str, str]]:
    """Yield rows of a CSV file, or of a CSV inside a .zip (first .csv, or `member`)."""
    path = Path(path)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if member:
                names = [n for n in names if Path(n).name == member]
            if not names:
                raise ValueError(f"No CSV {'named ' + member if member else ''} inside {path}")
            with zf.open(names[0]) as raw:
                yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        return
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def pick(row: dict[str, str], *names: str) -> str | None:
    """First non-empty value among column names (case-insensitive)."""
    lowered = {k.strip().lower(): v for k, v in row.items() if k is not None}
    for n in names:
        v = lowered.get(n.lower())
        if v is not None and str(v).strip() not in ("", "nan", "NaN", "None"):
            return str(v).strip()
    return None


def to_int(v: str | None) -> int | None:
    if v is None:
        return None
    try:
        return int(float(v))
    except ValueError:
        return None


def to_float(v: str | None) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except ValueError:
        return None
