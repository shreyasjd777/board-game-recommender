"""Tunable recommender rules, kept in one place so tuning never touches code.

Everything here follows the approved Phase 5 rules in the plan doc:
time buckets map to play time, skill maps to BGG weight ranges, and each
mood maps to BGG categories, mechanics and a few numeric signals.
"""

# --- Step 1: hard filters -------------------------------------------------

# Time buckets, in minutes. A game's typical play time must fall inside
# (low, high]. The first bucket includes games of exactly 30 minutes.
TIME_BUCKETS = {
    "under_30": {"label": "Under 30 min", "low": 0, "high": 30},
    "30_60": {"label": "30 to 60 min", "low": 30, "high": 60},
    "60_120": {"label": "1 to 2 hours", "low": 60, "high": 120},
    "120_plus": {"label": "2 hours or more", "low": 120, "high": None},
}

# Skill level -> BGG weight range (1 to 5), inclusive. Intermediate and
# experienced overlap on purpose (2.8 to 3.0), as approved.
SKILL_LEVELS = {
    "beginner": {"label": "Beginner", "min_weight": None, "max_weight": 2.0},
    "intermediate": {"label": "Intermediate", "min_weight": 2.0, "max_weight": 3.0},
    "experienced": {"label": "Experienced", "min_weight": 2.8, "max_weight": None},
}

PLAYER_COUNT_RANGE = (1, 12)

# --- Step 2: mood match ---------------------------------------------------
#
# Each mood is a list of signals. A game's mood score is the number of
# signals it has divided by `full_score_at`, capped at 1. Signal kinds:
#   any_mechanic / any_category  the game has at least one of the names
#   no_mechanic                  the game has none of the names
#   max_weight / min_weight      the game's weight is under / at least the value
#   min_max_players              the game supports at least this many players
#
# Names are compared case-insensitively with spacing around "/" ignored,
# so "Auction/Bidding" and "Auction / Bidding" both match.

MOODS = {
    "chill": {
        "label": "Chill",
        "blurb": "Relaxed, low-conflict games",
        "full_score_at": 3,
        "signals": [
            {"kind": "max_weight", "value": 2.5, "reason": "light rules"},
            {
                "kind": "any_mechanic",
                "names": ["Set Collection", "Tile Placement", "Pattern Building"],
            },
            {
                "kind": "no_mechanic",
                "names": ["Take That", "Player Elimination"],
                "reason": "no take-that or elimination",
            },
        ],
    },
    "competitive": {
        "label": "Competitive",
        "blurb": "Head-to-head, cut-throat play",
        "full_score_at": 2,
        "signals": [
            {"kind": "any_mechanic", "names": ["Take That"]},
            {"kind": "any_mechanic", "names": ["Area Majority / Influence"]},
            {"kind": "any_mechanic", "names": ["Auction / Bidding"]},
            {"kind": "any_mechanic", "names": ["Player Elimination"]},
        ],
    },
    "party": {
        "label": "Party",
        "blurb": "Big groups, laughs and table talk",
        "full_score_at": 2,
        "signals": [
            {"kind": "any_category", "names": ["Party Game", "Humor", "Word Game"]},
            {"kind": "any_mechanic", "names": ["Voting", "Team-Based Game", "Hidden Roles"]},
            {"kind": "min_max_players", "value": 6, "reason": "plays 6 or more"},
        ],
    },
    "strategic": {
        "label": "Strategic",
        "blurb": "Deep decisions and long-term plans",
        "full_score_at": 2,
        "signals": [
            {"kind": "min_weight", "value": 2.5, "reason": "meaty rules"},
            {
                "kind": "any_mechanic",
                # BGG's current name for deck building is "Deck, Bag, and Pool Building".
                "names": [
                    "Worker Placement",
                    "Hand Management",
                    "Deck Building",
                    "Deck, Bag, and Pool Building",
                ],
            },
            {"kind": "any_category", "names": ["Economic"]},
        ],
    },
    "coop": {
        "label": "Co-op",
        "blurb": "Win or lose together",
        "full_score_at": 1,
        "signals": [
            {"kind": "any_mechanic", "names": ["Cooperative Game"]},
        ],
    },
}

# --- Step 3: ranking ------------------------------------------------------

WEIGHTS = {
    "mood": 0.50,
    "rating": 0.35,
    "best_player_count": 0.15,
}

# The BGG Bayes rating is scaled to 0..1 between these values (clamped).
# Top-5,000 games sit roughly between 5.5 and 8.5.
BAYES_RATING_SCALE = (5.5, 8.5)

# The frontend shows this many results first, then this many more per click.
PAGE_SIZE = 5
