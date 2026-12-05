from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Game:
    """One game, in the same shape as the `games` + `game_tags` tables."""

    bgg_id: int
    name: str
    min_players: int
    max_players: int
    year: int | None = None
    best_players: tuple[int, ...] = ()
    min_time: int | None = None
    max_time: int | None = None
    weight: float | None = None
    avg_rating: float | None = None
    bayes_rating: float | None = None
    bgg_rank: int | None = None
    num_ratings: int = 0
    image_url: str | None = None
    description: str | None = None
    mechanics: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()

    @property
    def play_time(self) -> int | None:
        """Typical play time in minutes: BGG's playing time (the max), else the min."""
        return self.max_time or self.min_time

    @classmethod
    def from_dict(cls, d: dict) -> "Game":
        return cls(
            bgg_id=int(d["bgg_id"]),
            name=d["name"],
            year=d.get("year"),
            min_players=int(d["min_players"]),
            max_players=int(d["max_players"]),
            best_players=tuple(d.get("best_players") or ()),
            min_time=d.get("min_time"),
            max_time=d.get("max_time"),
            weight=_float(d.get("weight")),
            avg_rating=_float(d.get("avg_rating")),
            bayes_rating=_float(d.get("bayes_rating")),
            bgg_rank=d.get("bgg_rank"),
            num_ratings=int(d.get("num_ratings") or 0),
            image_url=d.get("image_url"),
            description=d.get("description"),
            mechanics=tuple(d.get("mechanics") or ()),
            categories=tuple(d.get("categories") or ()),
        )


def _float(v) -> float | None:
    return None if v is None else float(v)


@dataclass(frozen=True)
class Filters:
    players: int
    mood: str
    time: str
    skill: str


@dataclass
class Recommendation:
    game: Game
    score: float
    mood_score: float
    reasons: list[str] = field(default_factory=list)
