# Board Game Recommender

Answer four questions (player count, mood, time, skill level) and get ranked board game picks with current prices. The top 5 show first, with "Show more" for the rest. Each game has its own page with links to BoardGameGeek and retailers.

Free tiers only: Next.js on Vercel, FastAPI on Render, Postgres on Supabase.

## Layout

```
frontend/              Next.js app (form, results, game pages)
backend/api/           FastAPI routes
backend/recommender/   filters, mood rules, scoring (rules live in config.py)
backend/pipeline/      prices/ (one module per retailer), catalog/ (top-5,000 import)
backend/db/            schema.sql and the game repository
backend/data/          sample_games.json (approximate data until the BGG pull)
backend/tests/         pytest
.github/workflows/     tests and frontend build on every push
```

## Run locally

Backend (Python 3.12+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # leave DATABASE_URL empty to use the sample games
uvicorn api.main:app --reload
pytest -q
```

Frontend (Node 20+):

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev                 # http://localhost:3000
```

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/recommend` | `{players, mood, time, skill}` → every matching game, best first, with reasons |
| GET | `/games/{id}` | Game details; add the four filters as query params to get "why it matched" |
| GET | `/games/{id}/prices` | Cached prices; starts a background refresh if older than 24 hours |
| GET | `/options` | Form choices and labels |

## How it works

### Backend

```
Next.js (Vercel)  ->  FastAPI (Render)  ->  Postgres (Supabase)
```

- The frontend only talks to our FastAPI backend. It never calls BGG or a retailer directly.
- The catalog is the top ~5,000 BGG games, imported ahead of time by a script (see Catalog import) and loaded into Supabase by a GitHub Actions workflow. Searches only read our own database, never BGG.
- The backend keeps the whole catalog in memory (5,000 rows is small) and reloads it from Postgres every hour, so a search is just a pass over a list.
- Prices are the one live part. They're scraped only for the game someone is looking at, cached for a day, and refreshed in the background. The scrapers respect robots.txt and crawl delays (see Prices).

### Picking and ranking games

All the tunable rules live in `backend/recommender/config.py`; the logic is in `engine.py`. A search runs in three steps:

1. **Hard filters.** A game is dropped unless it supports the chosen player count, its play time falls in the chosen time bucket, and its BGG weight (complexity, 1 to 5) is in the range for the chosen skill level. For example, beginner means weight 2.0 or less.
2. **Mood match.** Each mood is a short list of signals taken from BGG mechanics, categories, and a few numbers. "Co-op" looks for the Cooperative Game mechanic; "Party" looks for party/humor categories, voting or team mechanics, and support for 6+ players. A game's mood score (0 to 1) is how many of those signals it hits.
3. **Score and sort.** Each remaining game gets a weighted score: 50% mood match, 35% BGG rating, and 15% for whether BGG players voted it best at your player count. Games are sorted by score (ties go to BGG rank), the top 5 are shown first, and "Show more" reveals the rest.

Each result also comes with a few short reasons (like "Co-op: Cooperative Game" or "Players rate it best at 4") built from the same signals, so it's clear why a game was picked.

## Prices

- Miniature Market: their robots.txt disallows `/search/` and asks for a 10 second crawl delay, so we never use their search. We match games against the product URLs in their published sitemap, then read the price from the product page's structured data.
- CoolStuffInc: written but not live-tested; the site was down on 2026-12-01.
- Amazon: a search link only, no price.

Every request goes through `pipeline/prices/http.py`, which checks robots.txt, waits between requests, and gives up instead of working around a block. Prices are fetched only for games someone is viewing, and kept for a day. A price at least 15% under the store's own regular price is marked as a deal.

## Catalog import (no BGG API needed)

The top 5,000 games come from two files, merged by BGG id:

1. **BGG ranks dump** (fresh ranks and ratings). While logged in to BGG, download the zip from <https://boardgamegeek.com/data_dumps/bg_ranks>. It holds `boardgames_ranks.csv`.
2. **Kaggle BGG dataset** (player counts, play time, weight, mechanics, categories, image, description). Download `games_detailed_info.csv` from <https://www.kaggle.com/datasets/jvanelteren/boardgamegeek-reviews>. The `games.csv` + `mechanics.csv` + `themes.csv` + `subcategories.csv` layout from <https://www.kaggle.com/datasets/threnjen/board-games-database-from-boardgamegeek> works too (pass the folder).

```bash
cd backend
# Check the result first (same shape as data/sample_games.json):
python -m pipeline.catalog --ranks ~/Downloads/boardgames_ranks.zip \
    --details ~/Downloads/games_detailed_info.csv --out data/catalog.json
# Then write to Supabase (uses DATABASE_URL):
python -m pipeline.catalog --ranks ~/Downloads/boardgames_ranks.zip \
    --details ~/Downloads/games_detailed_info.csv
```

- The dump decides who is in the top 5,000 and supplies name, year, rank and ratings. Kaggle supplies everything else.
- A ranked game Kaggle doesn't know (usually one newer than its snapshot) is skipped and the next ranked game takes its place. The import prints how many were skipped and the highest ranked ones.
- Re-running is safe: games are upserted and their tags replaced. `--prune` also deletes games that fell out of the top list, along with their retailer matches and prices.
- Without `--ranks`, the Kaggle file's own older ranks are used.
- `backend/data/catalog.json.gz` is the current build (BGG dump of 2026-12 + Kaggle `games_detailed_info2025.csv`). The **Load catalog into Supabase** workflow writes it to the database whenever it changes on `main`, or when run by hand from the Actions tab. It needs the `DATABASE_URL` repository secret. To load from your own machine instead: `python -m pipeline.catalog --from-json data/catalog.json.gz`.
- To use the full catalog locally without a database, set `SAMPLE_GAMES_PATH=data/catalog.json.gz`.
- The sources are swappable (`pipeline/catalog/base.py`: `RankSource`, `DetailSource`). When BGG API access arrives, a `bgg-api` detail source with the same `details(ids)` method plugs into the same merge and loader; the app is unaffected because it only reads our database.
- Keep the raw downloads out of git. BGG's data terms allow non-commercial use, and the repository is private, so only the trimmed build is committed.

## Database

`backend/db/schema.sql` creates the four tables (`games`, `game_tags`, `retailer_listings`, `prices`). Run it once in the Supabase SQL editor after creating the project, then set `DATABASE_URL`. Until then, the backend serves the sample games and keeps prices in memory.

## Deploy

- **Backend (Render, free):** `render.yaml` at the repo root is a Blueprint. Render > New > Blueprint > this repo. It builds from `backend/` with `pip install -r requirements.txt`, starts `uvicorn api.main:app --host 0.0.0.0 --port $PORT`, checks `/health`, and uses Python 3.12 (`backend/.python-version`). It asks for `DATABASE_URL` (Supabase Session pooler string) and `ALLOWED_ORIGINS` (the Vercel address).
- **Frontend (Vercel, free):** import the repo, set Root Directory to `frontend`, and add `NEXT_PUBLIC_API_URL` = the Render address. Next.js bakes this value in at build time, so redeploy after changing it.
- The free Render service sleeps after 15 minutes idle; the first request after that takes about a minute. The results page already says the server may be waking up.

## Secrets

Real values go in `backend/.env`, `frontend/.env.local` or the hosting dashboards, never in git. See the `.env.example` files.
