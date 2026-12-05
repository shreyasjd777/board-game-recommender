from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_uses_sample_data():
    assert client.get("/health").json() == {"ok": True, "source": "sample"}


def test_options_lists_form_choices():
    body = client.get("/options").json()
    assert [m["key"] for m in body["moods"]] == ["chill", "competitive", "party", "strategic", "coop"]
    assert body["page_size"] == 5


def test_recommend_returns_ranked_results():
    resp = client.post("/recommend", json={"players": 4, "mood": "coop", "time": "30_60", "skill": "beginner"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == len(body["results"]) > 0
    first = body["results"][0]
    assert first["game"]["bgg_url"].startswith("https://boardgamegeek.com/boardgame/")
    assert first["reasons"]


def test_recommend_rejects_bad_input():
    assert client.post("/recommend", json={"players": 4, "mood": "angry", "time": "30_60", "skill": "beginner"}).status_code == 422
    assert client.post("/recommend", json={"players": 99, "mood": "chill", "time": "30_60", "skill": "beginner"}).status_code == 422


def test_game_detail_with_match_reason():
    body = client.get("/games/30549", params={"players": 4, "mood": "coop", "time": "30_60", "skill": "intermediate"}).json()
    assert body["name"] == "Pandemic"
    assert body["amazon_url"].startswith("https://www.amazon.com/s?k=")
    assert body["match"]["reasons"][0].startswith("Co-op")


def test_game_not_found():
    assert client.get("/games/999999999").status_code == 404


def test_prices_endpoint_with_scrapers_disabled():
    body = client.get("/games/13/prices").json()
    assert {o["retailer"] for o in body["offers"]} == {"miniature_market", "coolstuffinc"}
    assert all(o["status"] == "disabled" for o in body["offers"])
