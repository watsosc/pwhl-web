-- 001: initial schema.
-- Times are stored as ISO-8601 UTC strings ("2026-12-29T03:00:00+00:00") so they sort
-- and compare correctly as text. JSON columns hold display-only payloads.

CREATE TABLE seasons (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    short_name  TEXT,
    kind        TEXT NOT NULL CHECK (kind IN ('regular', 'playoff', 'preseason')),
    start_date  TEXT,
    end_date    TEXT,
    is_current  INTEGER NOT NULL DEFAULT 0,
    loaded_at   TEXT  -- set once the season's games/stats have been loaded
);

CREATE TABLE teams (
    id        INTEGER PRIMARY KEY,
    code      TEXT NOT NULL,
    name      TEXT NOT NULL,
    city      TEXT,
    nickname  TEXT,
    logo_url  TEXT
);

-- Conference ("division" in the feed) membership can change between seasons.
CREATE TABLE team_seasons (
    team_id          INTEGER NOT NULL REFERENCES teams(id),
    season_id        INTEGER NOT NULL REFERENCES seasons(id),
    conference_id    INTEGER,
    conference_name  TEXT,
    PRIMARY KEY (team_id, season_id)
);

CREATE TABLE players (
    id          INTEGER PRIMARY KEY,
    first_name  TEXT,
    last_name   TEXT,
    position    TEXT,
    jersey      INTEGER,
    updated_at  TEXT NOT NULL
);
CREATE INDEX players_name ON players (last_name, first_name);

CREATE TABLE games (
    id                INTEGER PRIMARY KEY,
    season_id         INTEGER NOT NULL REFERENCES seasons(id),
    game_number       INTEGER,
    start_time        TEXT,            -- UTC ISO
    time_tbd          INTEGER NOT NULL DEFAULT 0,
    home_team_id      INTEGER NOT NULL REFERENCES teams(id),
    away_team_id      INTEGER NOT NULL REFERENCES teams(id),
    status            TEXT NOT NULL,   -- scheduled | live | final | unknown
    status_code       INTEGER,
    status_text       TEXT,
    home_score        INTEGER,
    away_score        INTEGER,
    period            INTEGER,
    period_label      TEXT,
    clock_seconds     INTEGER,         -- time remaining in the period (scorebar)
    intermission      INTEGER NOT NULL DEFAULT 0,
    overtime          INTEGER NOT NULL DEFAULT 0,
    shootout          INTEGER NOT NULL DEFAULT 0,
    venue             TEXT,
    attendance        INTEGER,
    broadcasters      TEXT NOT NULL DEFAULT '[]',  -- JSON list
    feed_modified_at  TEXT,
    detail_synced_at  TEXT,            -- last box score + play-by-play fetch
    finalized_at      TEXT,            -- first detail fetch after the game went final
    final_rechecks    INTEGER NOT NULL DEFAULT 0,
    updated_at        TEXT NOT NULL
);
CREATE INDEX games_season_start ON games (season_id, start_time);
CREATE INDEX games_start ON games (start_time);
CREATE INDEX games_status ON games (status);

-- Normalized BoxScore model as JSON: periods, scoring/penalty summaries, stars, officials.
CREATE TABLE game_boxscores (
    game_id     INTEGER PRIMARY KEY REFERENCES games(id),
    payload     TEXT NOT NULL,
    fetched_at  TEXT NOT NULL
);

CREATE TABLE skater_game_stats (
    game_id           INTEGER NOT NULL REFERENCES games(id),
    player_id         INTEGER NOT NULL,
    team_id           INTEGER NOT NULL,
    jersey            INTEGER,
    position          TEXT,
    starting          INTEGER NOT NULL DEFAULT 0,
    goals             INTEGER NOT NULL DEFAULT 0,
    assists           INTEGER NOT NULL DEFAULT 0,
    points            INTEGER NOT NULL DEFAULT 0,
    penalty_minutes   INTEGER NOT NULL DEFAULT 0,
    plus_minus        INTEGER NOT NULL DEFAULT 0,
    shots             INTEGER NOT NULL DEFAULT 0,
    hits              INTEGER NOT NULL DEFAULT 0,
    blocked_shots     INTEGER NOT NULL DEFAULT 0,
    faceoff_wins      INTEGER NOT NULL DEFAULT 0,
    faceoff_attempts  INTEGER NOT NULL DEFAULT 0,
    toi_seconds       INTEGER,
    PRIMARY KEY (game_id, player_id)
);
CREATE INDEX skater_game_stats_player ON skater_game_stats (player_id);

CREATE TABLE goalie_game_stats (
    game_id        INTEGER NOT NULL REFERENCES games(id),
    player_id      INTEGER NOT NULL,
    team_id        INTEGER NOT NULL,
    jersey         INTEGER,
    starting       INTEGER NOT NULL DEFAULT 0,
    shots_against  INTEGER NOT NULL DEFAULT 0,
    goals_against  INTEGER NOT NULL DEFAULT 0,
    saves          INTEGER NOT NULL DEFAULT 0,
    toi_seconds    INTEGER,
    decision       TEXT,  -- W | L | OTL | SOL
    PRIMARY KEY (game_id, player_id)
);
CREATE INDEX goalie_game_stats_player ON goalie_game_stats (player_id);

CREATE TABLE game_events (
    game_id              INTEGER NOT NULL REFERENCES games(id),
    key                  TEXT NOT NULL,
    seq                  INTEGER NOT NULL,
    type                 TEXT NOT NULL,
    period               INTEGER,
    period_label         TEXT,
    period_seconds       INTEGER,  -- elapsed in the period
    team_id              INTEGER,
    player_id            INTEGER,
    secondary_player_id  INTEGER,
    goalie_id            INTEGER,
    x                    INTEGER,
    y                    INTEGER,
    details              TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (game_id, key)
);
CREATE INDEX game_events_seq ON game_events (game_id, seq);

CREATE TABLE game_previews (
    game_id     INTEGER PRIMARY KEY REFERENCES games(id),
    payload     TEXT NOT NULL,
    fetched_at  TEXT NOT NULL
);

CREATE TABLE standings (
    season_id                   INTEGER NOT NULL REFERENCES seasons(id),
    team_id                     INTEGER NOT NULL REFERENCES teams(id),
    group_index                 INTEGER NOT NULL,
    rank                        INTEGER,
    overall_rank                INTEGER,
    games_played                INTEGER NOT NULL,
    regulation_wins             INTEGER NOT NULL,
    non_regulation_wins         INTEGER NOT NULL,
    regulation_losses           INTEGER NOT NULL,
    non_regulation_losses       INTEGER NOT NULL,
    points                      INTEGER NOT NULL,
    goals_for                   INTEGER NOT NULL,
    goals_against               INTEGER NOT NULL,
    points_pct                  REAL,
    streak                      TEXT,
    games_remaining             INTEGER,
    clinch                      TEXT,
    ot_wins                     INTEGER,
    ot_losses                   INTEGER,
    shootout_wins               INTEGER,
    shootout_losses             INTEGER,
    power_play_goals            INTEGER,
    power_play_opportunities    INTEGER,
    power_play_pct              REAL,
    power_play_goals_against    INTEGER,
    times_short_handed          INTEGER,
    penalty_kill_pct            REAL,
    short_handed_goals_for      INTEGER,
    short_handed_goals_against  INTEGER,
    updated_at                  TEXT NOT NULL,
    PRIMARY KEY (season_id, team_id)
);

CREATE TABLE skater_season_stats (
    season_id             INTEGER NOT NULL REFERENCES seasons(id),
    player_id             INTEGER NOT NULL,
    name                  TEXT NOT NULL,
    team_id               INTEGER,
    team_code             TEXT,
    position              TEXT,
    rookie                INTEGER NOT NULL DEFAULT 0,
    active                INTEGER NOT NULL DEFAULT 1,
    games_played          INTEGER NOT NULL DEFAULT 0,
    goals                 INTEGER NOT NULL DEFAULT 0,
    assists               INTEGER NOT NULL DEFAULT 0,
    points                INTEGER NOT NULL DEFAULT 0,
    plus_minus            INTEGER NOT NULL DEFAULT 0,
    penalty_minutes       INTEGER NOT NULL DEFAULT 0,
    shots                 INTEGER NOT NULL DEFAULT 0,
    shooting_pct          REAL,
    power_play_goals      INTEGER NOT NULL DEFAULT 0,
    power_play_assists    INTEGER NOT NULL DEFAULT 0,
    short_handed_goals    INTEGER NOT NULL DEFAULT 0,
    short_handed_assists  INTEGER NOT NULL DEFAULT 0,
    game_winning_goals    INTEGER,
    hits                  INTEGER,
    blocked_shots         INTEGER,
    faceoff_wins          INTEGER,
    faceoff_attempts      INTEGER,
    toi_per_game          TEXT,
    extra                 TEXT NOT NULL DEFAULT '{}',
    updated_at            TEXT NOT NULL,
    PRIMARY KEY (season_id, player_id)
);

CREATE TABLE goalie_season_stats (
    season_id        INTEGER NOT NULL REFERENCES seasons(id),
    player_id        INTEGER NOT NULL,
    name             TEXT NOT NULL,
    team_id          INTEGER,
    team_code        TEXT,
    rookie           INTEGER NOT NULL DEFAULT 0,
    active           INTEGER NOT NULL DEFAULT 1,
    games_played     INTEGER NOT NULL DEFAULT 0,
    minutes          INTEGER,
    wins             INTEGER NOT NULL DEFAULT 0,
    losses           INTEGER NOT NULL DEFAULT 0,
    ot_losses        INTEGER NOT NULL DEFAULT 0,
    shootout_losses  INTEGER NOT NULL DEFAULT 0,
    shots_against    INTEGER NOT NULL DEFAULT 0,
    saves            INTEGER NOT NULL DEFAULT 0,
    goals_against    INTEGER NOT NULL DEFAULT 0,
    save_pct         REAL,
    gaa              REAL,
    shutouts         INTEGER NOT NULL DEFAULT 0,
    extra            TEXT NOT NULL DEFAULT '{}',
    updated_at       TEXT NOT NULL,
    PRIMARY KEY (season_id, player_id)
);

-- Normalized PlayerProfile model as JSON, keyed by the season of its game log.
CREATE TABLE player_profiles (
    player_id   INTEGER NOT NULL,
    season_id   INTEGER NOT NULL,
    payload     TEXT NOT NULL,
    fetched_at  TEXT NOT NULL,
    PRIMARY KEY (player_id, season_id)
);

CREATE TABLE awards (
    award         TEXT NOT NULL,
    season_label  TEXT NOT NULL,
    result        TEXT NOT NULL,
    name          TEXT NOT NULL,
    team_code     TEXT,
    player_id     INTEGER,
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (award, season_label, result, name)
);
CREATE INDEX awards_player ON awards (player_id);

-- Empty for now; the News tab renders from this once sources are added.
CREATE TABLE news_articles (
    id            INTEGER PRIMARY KEY,
    source        TEXT NOT NULL,
    url           TEXT NOT NULL UNIQUE,
    title         TEXT NOT NULL,
    summary       TEXT,
    image_url     TEXT,
    published_at  TEXT NOT NULL,
    team_ids      TEXT NOT NULL DEFAULT '[]',
    tags          TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX news_published ON news_articles (published_at);

-- Bookkeeping for the sync worker (last success/failure per job).
CREATE TABLE sync_state (
    job              TEXT PRIMARY KEY,
    last_success_at  TEXT,
    last_error_at    TEXT,
    last_error       TEXT
);
