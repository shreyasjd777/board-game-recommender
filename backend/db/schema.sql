-- Board Game Recommender: database schema for Supabase Postgres.
--
-- Not run yet. Once the Supabase project exists, run this once in the
-- Supabase SQL editor (or `psql "$DATABASE_URL" -f backend/db/schema.sql`).
-- Every statement is idempotent, so re-running it is safe.
--
-- Four tables, as in the plan:
--   games              one row per BGG game (top 5,000 by rank)
--   game_tags          mechanics and categories per game
--   retailer_listings  which retailer product page matches which game
--   prices             latest price per game and retailer (no history)

create table if not exists games (
    bgg_id        integer primary key,
    name          text        not null,
    year          integer,
    min_players   smallint    not null check (min_players >= 1),
    max_players   smallint    not null check (max_players >= min_players),
    -- Player counts the BGG community poll votes "Best" for, e.g. {3,4}.
    best_players  smallint[]  not null default '{}',
    min_time      smallint,                   -- minutes
    max_time      smallint,                   -- minutes; BGG "playingtime"
    weight        numeric(3,2) check (weight between 0 and 5),  -- 1 to 5 complexity
    avg_rating    numeric(4,2),
    bayes_rating  numeric(4,2),
    bgg_rank      integer,
    num_ratings   integer     not null default 0,
    image_url     text,
    description   text,
    updated_at    timestamptz not null default now()
);

create index if not exists games_players_idx on games (min_players, max_players);
create index if not exists games_weight_idx  on games (weight);
create index if not exists games_rank_idx    on games (bgg_rank);

create table if not exists game_tags (
    bgg_id    integer not null references games (bgg_id) on delete cascade,
    tag_type  text    not null check (tag_type in ('mechanic', 'category')),
    tag_name  text    not null,
    primary key (bgg_id, tag_type, tag_name)
);

create index if not exists game_tags_name_idx on game_tags (tag_type, tag_name);

create table if not exists retailer_listings (
    bgg_id            integer  not null references games (bgg_id) on delete cascade,
    retailer          text     not null,          -- 'miniature_market', 'coolstuffinc'
    listing_url       text     not null,
    match_confidence  numeric(5,2) not null,      -- 0 to 100 from rapidfuzz
    confirmed         boolean  not null default false,  -- set true after a hand check
    matched_at        timestamptz not null default now(),
    primary key (bgg_id, retailer)
);

-- Latest value only: each fetch overwrites the row (no price history).
create table if not exists prices (
    bgg_id         integer  not null references games (bgg_id) on delete cascade,
    retailer       text     not null,
    price          numeric(8,2),
    regular_price  numeric(8,2),
    in_stock       boolean,
    url            text,
    fetched_at     timestamptz not null default now(),
    primary key (bgg_id, retailer)
);

-- The backend connects with the service connection string, and the
-- browser never talks to the database directly, so turn on row level
-- security with no policies: Supabase's public API keys can then read
-- nothing, while the backend's direct Postgres connection is unaffected.
alter table games             enable row level security;
alter table game_tags         enable row level security;
alter table retailer_listings enable row level security;
alter table prices            enable row level security;
