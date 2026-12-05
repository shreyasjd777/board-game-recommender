"""FastAPI app: POST /recommend, GET /games/{id}, GET /games/{id}/prices.

Run locally from the backend folder:
    uvicorn api.main:app --reload
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import settings
from db.repository import GameRepository, JsonGameRepository, PostgresGameRepository
from pipeline.prices.coolstuffinc import CoolStuffInc
from pipeline.prices.http import PoliteClient
from pipeline.prices.links import amazon_search_url, bgg_url
from pipeline.prices.miniature_market import MiniatureMarket
from pipeline.prices.service import PriceService
from pipeline.prices.store import MemoryPriceStore, PostgresPriceStore
from recommender import config
from recommender.engine import InvalidFilters, explain, recommend
from recommender.models import Filters, Game, Recommendation

app = FastAPI(title="Board Game Recommender API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


# --- wiring ---------------------------------------------------------------


@lru_cache
def get_repository() -> GameRepository:
    if settings.DATABASE_URL:
        return PostgresGameRepository(settings.DATABASE_URL)
    return JsonGameRepository(settings.SAMPLE_GAMES_PATH)


@lru_cache
def get_price_service() -> PriceService:
    repo = get_repository()
    store = PostgresPriceStore(repo.engine) if isinstance(repo, PostgresGameRepository) else MemoryPriceStore()
    client = PoliteClient()
    return PriceService(
        store,
        retailers=[MiniatureMarket(client), CoolStuffInc(client)],
        enabled=settings.ENABLE_SCRAPERS,
    )


# --- schemas --------------------------------------------------------------

MoodKey = Literal["chill", "competitive", "party", "strategic", "coop"]
TimeKey = Literal["under_30", "30_60", "60_120", "120_plus"]
SkillKey = Literal["beginner", "intermediate", "experienced"]


class RecommendRequest(BaseModel):
    players: int = Field(ge=config.PLAYER_COUNT_RANGE[0], le=config.PLAYER_COUNT_RANGE[1])
    mood: MoodKey
    time: TimeKey
    skill: SkillKey


def game_summary(game: Game) -> dict:
    return {
        "bgg_id": game.bgg_id,
        "name": game.name,
        "year": game.year,
        "min_players": game.min_players,
        "max_players": game.max_players,
        "best_players": list(game.best_players),
        "min_time": game.min_time,
        "max_time": game.max_time,
        "weight": game.weight,
        "bayes_rating": game.bayes_rating,
        "avg_rating": game.avg_rating,
        "bgg_rank": game.bgg_rank,
        "image_url": game.image_url,
        "bgg_url": bgg_url(game.bgg_id),
    }


def rec_json(rec: Recommendation) -> dict:
    return {
        "game": game_summary(rec.game),
        "score": rec.score,
        "mood_score": rec.mood_score,
        "reasons": rec.reasons,
    }


# --- routes ---------------------------------------------------------------


@app.get("/health")
def health() -> dict:
    return {"ok": True, "source": "postgres" if settings.DATABASE_URL else "sample"}


@app.get("/options")
def options() -> dict:
    """Labels for the form, straight from the recommender config."""
    return {
        "players": {"min": config.PLAYER_COUNT_RANGE[0], "max": config.PLAYER_COUNT_RANGE[1]},
        "moods": [{"key": k, "label": v["label"], "blurb": v["blurb"]} for k, v in config.MOODS.items()],
        "times": [{"key": k, "label": v["label"]} for k, v in config.TIME_BUCKETS.items()],
        "skills": [{"key": k, "label": v["label"]} for k, v in config.SKILL_LEVELS.items()],
        "page_size": config.PAGE_SIZE,
    }


@app.post("/recommend")
def post_recommend(req: RecommendRequest, repo: GameRepository = Depends(get_repository)) -> dict:
    filters = Filters(players=req.players, mood=req.mood, time=req.time, skill=req.skill)
    try:
        results = recommend(repo.all_games(), filters)
    except InvalidFilters as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"total": len(results), "page_size": config.PAGE_SIZE, "results": [rec_json(r) for r in results]}


@app.get("/games/{bgg_id}")
def get_game(
    bgg_id: int,
    players: int | None = Query(default=None),
    mood: MoodKey | None = None,
    time: TimeKey | None = None,
    skill: SkillKey | None = None,
    repo: GameRepository = Depends(get_repository),
) -> dict:
    game = repo.get(bgg_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    body = game_summary(game) | {
        "description": game.description,
        "mechanics": list(game.mechanics),
        "categories": list(game.categories),
        "num_ratings": game.num_ratings,
        "amazon_url": amazon_search_url(game.name),
        "match": None,
    }
    # When the visitor came from a search, explain why the game matched.
    if None not in (players, mood, time, skill):
        try:
            body["match"] = rec_json(explain(game, Filters(players, mood, time, skill)))
        except InvalidFilters:
            pass
    return body


@app.get("/games/{bgg_id}/prices")
def get_prices(
    bgg_id: int,
    repo: GameRepository = Depends(get_repository),
    prices: PriceService = Depends(get_price_service),
) -> dict:
    game = repo.get(bgg_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return prices.prices_for(game)
