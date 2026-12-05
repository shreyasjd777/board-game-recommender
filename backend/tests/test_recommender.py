import pytest

import settings
from db.repository import JsonGameRepository
from recommender import config
from recommender.engine import (
    InvalidFilters,
    fits_players,
    fits_skill,
    fits_time,
    mood_match,
    rating_score,
    recommend,
)
from recommender.models import Filters, Game


def g(**kw) -> Game:
    base = dict(bgg_id=1, name="Test", min_players=2, max_players=4, max_time=45, weight=2.0, bayes_rating=7.0)
    base.update(kw)
    return Game(**base)


@pytest.fixture(scope="module")
def games():
    return JsonGameRepository(settings.SAMPLE_GAMES_PATH).all_games()


# --- hard filters -----------------------------------------------------------


def test_player_filter_is_inclusive():
    game = g(min_players=2, max_players=4)
    assert fits_players(game, 2) and fits_players(game, 4)
    assert not fits_players(game, 1) and not fits_players(game, 5)


@pytest.mark.parametrize(
    "minutes,bucket,ok",
    [
        (15, "under_30", True),
        (30, "under_30", True),
        (31, "under_30", False),
        (30, "30_60", False),
        (45, "30_60", True),
        (60, "30_60", True),
        (90, "60_120", True),
        (120, "60_120", True),
        (121, "120_plus", True),
        (120, "120_plus", False),
    ],
)
def test_time_buckets(minutes, bucket, ok):
    assert fits_time(g(min_time=None, max_time=minutes), bucket) is ok


def test_time_uses_max_then_min():
    assert fits_time(g(min_time=20, max_time=None), "under_30")
    assert not fits_time(g(min_time=None, max_time=None), "under_30")


@pytest.mark.parametrize(
    "weight,skill,ok",
    [
        (1.5, "beginner", True),
        (2.0, "beginner", True),
        (2.01, "beginner", False),
        (2.0, "intermediate", True),
        (3.0, "intermediate", True),
        (3.1, "intermediate", False),
        (2.8, "experienced", True),
        (2.79, "experienced", False),
        (2.9, "intermediate", True),  # overlap is intended
    ],
)
def test_skill_weight_ranges(weight, skill, ok):
    assert fits_skill(g(weight=weight), skill) is ok


# --- mood rules -------------------------------------------------------------


def test_chill_full_score():
    game = g(weight=1.8, mechanics=("Tile Placement",))
    score, hits = mood_match(game, "chill")
    assert score == 1.0
    assert "Tile Placement" in hits


def test_chill_penalised_by_take_that():
    calm = g(weight=1.8, mechanics=("Set Collection",))
    mean = g(weight=1.8, mechanics=("Set Collection", "Take That"))
    assert mood_match(calm, "chill")[0] > mood_match(mean, "chill")[0]


def test_competitive_saturates_at_two_signals():
    one = g(mechanics=("Take That",))
    two = g(mechanics=("Take That", "Area Majority / Influence"))
    three = g(mechanics=("Take That", "Area Majority / Influence", "Player Elimination"))
    assert mood_match(one, "competitive")[0] == 0.5
    assert mood_match(two, "competitive")[0] == 1.0
    assert mood_match(three, "competitive")[0] == 1.0


def test_tag_names_match_regardless_of_slash_spacing():
    game = g(mechanics=("Auction/Bidding",))
    assert mood_match(game, "competitive")[0] == 0.5


def test_party_signals():
    game = g(max_players=8, categories=("Party Game",), mechanics=("Voting",))
    assert mood_match(game, "party")[0] == 1.0


def test_strategic_accepts_bgg_deck_building_name():
    game = g(weight=2.0, mechanics=("Deck, Bag, and Pool Building",))
    assert mood_match(game, "strategic")[0] == 0.5


def test_coop_is_binary():
    assert mood_match(g(mechanics=("Cooperative Game",)), "coop")[0] == 1.0
    assert mood_match(g(mechanics=("Hand Management",)), "coop")[0] == 0.0


def test_every_mood_signal_kind_is_known():
    for mood in config.MOODS:
        mood_match(g(), mood)  # raises on an unknown kind


# --- ranking ----------------------------------------------------------------


def test_rating_scaled_and_clamped():
    lo, hi = config.BAYES_RATING_SCALE
    assert rating_score(g(bayes_rating=lo - 1)) == 0.0
    assert rating_score(g(bayes_rating=hi + 1)) == 1.0
    assert rating_score(g(bayes_rating=(lo + hi) / 2)) == pytest.approx(0.5)


def test_weights_sum_to_one():
    assert sum(config.WEIGHTS.values()) == pytest.approx(1.0)


def test_invalid_filters_rejected(games):
    with pytest.raises(InvalidFilters):
        recommend(games, Filters(players=4, mood="angry", time="30_60", skill="beginner"))
    with pytest.raises(InvalidFilters):
        recommend(games, Filters(players=0, mood="chill", time="30_60", skill="beginner"))


# --- sample searches (the plan's automatic check) ---------------------------

SAMPLE_SEARCHES = [
    Filters(p, mood, time, skill)
    for p in (2, 4, 6)
    for mood in config.MOODS
    for time in ("under_30", "30_60", "60_120")
    for skill in ("beginner", "intermediate", "experienced")
]


@pytest.mark.parametrize("filters", SAMPLE_SEARCHES, ids=lambda f: f"{f.players}-{f.mood}-{f.time}-{f.skill}")
def test_every_result_meets_hard_limits(games, filters):
    results = recommend(games, filters)
    for r in results:
        assert fits_players(r.game, filters.players)
        assert fits_time(r.game, filters.time)
        assert fits_skill(r.game, filters.skill)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert all(r.reasons for r in results)


def test_coop_search_puts_coop_games_first(games):
    results = recommend(games, Filters(4, "coop", "30_60", "beginner"))
    assert results, "expected matches in the sample data"
    assert "Cooperative Game" in results[0].game.mechanics


def test_party_search_for_six(games):
    top = [r.game.name for r in recommend(games, Filters(6, "party", "under_30", "beginner"))[:5]]
    assert "Codenames" in top


def test_strategic_experienced_long(games):
    top = recommend(games, Filters(3, "strategic", "60_120", "experienced"))[:5]
    assert top and all(r.mood_score >= 0.5 for r in top)
