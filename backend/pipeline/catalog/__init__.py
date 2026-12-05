"""Catalog ingest: build the top-5,000 `games` + `game_tags` rows.

Ranks and details come from separate, swappable sources:

- ranks:   who is in the top 5,000 and in what order (BGG ranks dump CSV)
- details: player count, time, weight, mechanics, categories... (a Kaggle
           BGG dataset now; the BGG XML API later)

`merge.build_catalog` joins them by BGG id, and `load.py` writes the result
to Postgres or to a JSON file. The app only ever reads our own database, so
swapping a source never touches the recommender or the API.
"""
