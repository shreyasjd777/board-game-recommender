import csv
import json
import zipfile

import pytest

from db.repository import JsonGameRepository
from pipeline.catalog.__main__ import main
from pipeline.catalog.bgg_dump import BggRanksDump
from pipeline.catalog.kaggle import KaggleDetails, clean_description, parse_best_players
from pipeline.catalog.load import UPSERT_GAME, tag_rows
from pipeline.catalog.merge import build_catalog

DUMP_HEADER = [
    "id", "name", "yearpublished", "rank", "bayesaverage", "average", "usersrated",
    "is_expansion", "abstracts_rank", "cgs_rank", "childrensgames_rank", "familygames_rank",
    "partygames_rank", "strategygames_rank", "thematic_rank", "wargames_rank",
]
DUMP_ROWS = [
    [224517, "Brass: Birmingham", 2018, 1, 8.40, 8.57, 50000, 0, "", "", "", "", "", 1, "", ""],
    [999999, "Brand New Game", 2026, 2, 8.30, 8.90, 3000, 0, "", "", "", "", "", "", "", ""],
    [13, "CATAN", 1995, 3, 6.90, 7.10, 130000, 0, "", "", "", 400, "", "", "", ""],
    [822, "Carcassonne", 2000, 4, 7.30, 7.40, 130000, 0, "", "", "", 100, "", "", "", ""],
    [555, "Unranked Thing", 2020, 0, 5.50, 6.0, 40, 0, "", "", "", "", "", "", "", ""],
    [777, "Some Expansion", 2020, 5, 7.0, 7.5, 900, 1, "", "", "", "", "", "", "", ""],
]

POLL_CATAN = repr([
    {"@numplayers": "3", "result": [{"@value": "Best", "@numvotes": "300"},
                                    {"@value": "Recommended", "@numvotes": "700"},
                                    {"@value": "Not Recommended", "@numvotes": "50"}]},
    {"@numplayers": "4", "result": [{"@value": "Best", "@numvotes": "1500"},
                                    {"@value": "Recommended", "@numvotes": "300"},
                                    {"@value": "Not Recommended", "@numvotes": "20"}]},
    {"@numplayers": "4+", "result": [{"@value": "Best", "@numvotes": "9"},
                                     {"@value": "Recommended", "@numvotes": "1"},
                                     {"@value": "Not Recommended", "@numvotes": "1"}]},
])

DETAILED_HEADER = [
    "", "type", "id", "thumbnail", "image", "primary", "description", "yearpublished",
    "minplayers", "maxplayers", "suggested_num_players", "playingtime", "minplaytime",
    "maxplaytime", "boardgamecategory", "boardgamemechanic", "usersrated", "average",
    "bayesaverage", "Board Game Rank", "averageweight",
]
DETAILED_ROWS = [
    [0, "boardgame", 13, "t.jpg", "https://img/catan.jpg", "Catan",
     "Trade &amp;amp; build.&#10;&#10;Settle the island.", 1995, 3, 4, POLL_CATAN, 120, 60, 120,
     "['Economic', 'Negotiation']", "['Dice Rolling', 'Trading']", 120000, 7.1, 6.9, 500, 2.29],
    [1, "boardgame", 224517, "", "https://img/brass.jpg", "Brass: Birmingham", "Build networks.",
     2018, 2, 4, "", 120, 60, 120, "['Economic', 'Industry / Manufacturing']",
     "['Hand Management', 'Network and Route Building']", 40000, 8.6, 8.4, 1, 3.87],
    [2, "boardgame", 822, "", "", "Carcassonne", "", 2000, 0, 0, "", 45, 30, 45,
     "['Medieval']", "['Tile Placement']", 120000, 7.4, 7.3, 200, 1.9],
]

THRENJEN_GAMES = [
    ["BGGId", "Name", "Description", "YearPublished", "GameWeight", "AvgRating", "BayesAvgRating",
     "MinPlayers", "MaxPlayers", "BestPlayers", "MfgPlaytime", "ComMinPlaytime", "ComMaxPlaytime",
     "NumUserRatings", "ImagePath", "Rank:boardgame"],
    [13, "Catan", "Trade and build", 1995, 2.3, 7.1, 6.9, 3, 4, 4, 120, 60, 120, 100000,
     "https://img/catan.jpg", 400],
    [822, "Carcassonne", "Tiles", 2000, 1.9, 7.4, 7.3, 2, 5, 2, 45, 30, 45, 100000, "", 190],
]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return path


@pytest.fixture
def dump_csv(tmp_path):
    return write_csv(tmp_path / "boardgames_ranks.csv", DUMP_HEADER, DUMP_ROWS)


@pytest.fixture
def detailed_csv(tmp_path):
    return write_csv(tmp_path / "games_detailed_info.csv", DETAILED_HEADER, DETAILED_ROWS)


def test_dump_keeps_ranked_base_games_in_rank_order(dump_csv):
    entries = BggRanksDump(dump_csv).ranked_games()
    assert [e.bgg_id for e in entries] == [224517, 999999, 13, 822]
    assert entries[0].bayes_rating == 8.40 and entries[0].num_ratings == 50000


def test_dump_reads_the_downloaded_zip(dump_csv, tmp_path):
    z = tmp_path / "boardgames_ranks.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(dump_csv, "boardgames_ranks.csv")
    assert len(BggRanksDump(z).ranked_games()) == 4


def test_detailed_info_layout(detailed_csv):
    d = KaggleDetails(detailed_csv).details([13])[13]
    assert (d.min_players, d.max_players) == (3, 4)
    assert (d.min_time, d.max_time) == (60, 120)
    assert d.weight == 2.29
    assert d.categories == ("Economic", "Negotiation")
    assert d.mechanics == ("Dice Rolling", "Trading")
    assert d.best_players == (4,)
    assert d.description == "Trade & build. Settle the island."


def test_threnjen_layout_reads_one_hot_tags(tmp_path):
    write_csv(tmp_path / "games.csv", THRENJEN_GAMES[0], THRENJEN_GAMES[1:])
    write_csv(tmp_path / "mechanics.csv", ["BGGId", "Dice Rolling", "Trading", "Tile Placement"],
              [[13, 1, 1, 0], [822, 0, 0, 1]])
    write_csv(tmp_path / "themes.csv", ["BGGId", "Medieval", "Economic"], [[13, 0, 1], [822, 1, 0]])
    write_csv(tmp_path / "subcategories.csv", ["BGGId", "Territory Building"], [[13, 0], [822, 1]])
    src = KaggleDetails(tmp_path)  # folder works too
    catan, carc = src.details([13])[13], src.details([822])[822]
    assert catan.mechanics == ("Dice Rolling", "Trading")
    assert catan.categories == ("Economic",)
    assert carc.categories == ("Medieval", "Territory Building")
    assert catan.best_players == (4,) and (catan.min_time, catan.max_time) == (60, 120)


def test_unknown_layout_is_a_clear_error(tmp_path):
    bad = write_csv(tmp_path / "x.csv", ["foo", "bar"], [[1, 2]])
    with pytest.raises(ValueError, match="Unrecognised Kaggle layout"):
        KaggleDetails(bad)


def test_merge_prefers_dump_numbers_and_backfills_skipped_games(dump_csv, detailed_csv):
    games, report = build_catalog(BggRanksDump(dump_csv), KaggleDetails(detailed_csv), limit=2)
    assert [g["bgg_id"] for g in games] == [224517, 13]
    catan = games[1]
    assert catan["name"] == "CATAN" and catan["bgg_rank"] == 3  # dump wins
    assert catan["bayes_rating"] == 6.9 and catan["num_ratings"] == 130000
    assert catan["weight"] == 2.29 and catan["mechanics"] == ["Dice Rolling", "Trading"]
    assert [e.name for e in report.skipped_no_details] == ["Brand New Game"]


def test_merge_skips_games_without_player_counts(dump_csv, detailed_csv):
    games, report = build_catalog(BggRanksDump(dump_csv), KaggleDetails(detailed_csv))
    assert 822 not in [g["bgg_id"] for g in games]
    assert [e.bgg_id for e in report.skipped_incomplete] == [822]


def test_cli_writes_json_the_app_can_read(dump_csv, detailed_csv, tmp_path):
    out = tmp_path / "catalog.json"
    assert main(["--ranks", str(dump_csv), "--details", str(detailed_csv), "--out", str(out)]) == 0
    repo = JsonGameRepository(out)
    assert [g.bgg_id for g in repo.all_games()] == [224517, 13]
    assert repo.get(13).categories == ("Economic", "Negotiation")
    assert json.loads(out.read_text())["games"][0]["bgg_rank"] == 1


def test_cli_without_ranks_falls_back_to_kaggle_ranks(detailed_csv, tmp_path):
    out = tmp_path / "catalog.json"
    assert main(["--details", str(detailed_csv), "--out", str(out)]) == 0
    games = json.loads(out.read_text())["games"]
    assert [g["bgg_id"] for g in games] == [224517, 13]


def test_sql_and_tag_rows():
    assert "on conflict (bgg_id) do update" in UPSERT_GAME
    rows = tag_rows([{"bgg_id": 1, "mechanics": ["A", "A"], "categories": ["B"]}])
    assert rows == [
        {"bgg_id": 1, "tag_type": "mechanic", "tag_name": "A"},
        {"bgg_id": 1, "tag_type": "category", "tag_name": "B"},
    ]


def test_helpers():
    assert clean_description(None) is None
    assert len(clean_description("Word. " * 400)) <= 1201
    assert parse_best_players("not a poll", 4) == ()


def test_gzip_round_trip_and_from_json(dump_csv, detailed_csv, tmp_path, monkeypatch):
    out = tmp_path / "catalog.json.gz"
    assert main(["--ranks", str(dump_csv), "--details", str(detailed_csv), "--out", str(out)]) == 0
    assert [g.bgg_id for g in JsonGameRepository(out).all_games()] == [224517, 13]

    written = {}
    monkeypatch.setattr(
        "pipeline.catalog.__main__.write_postgres",
        lambda games, url, prune=False: written.update(n=len(games), url=url)
        or {"games": len(games), "tags": 0, "pruned": 0},
    )
    assert main(["--from-json", str(out), "--database-url", "postgresql://x"]) == 0
    assert written == {"n": 2, "url": "postgresql://x"}
