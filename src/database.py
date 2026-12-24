
import sqlite3
from config import DATABASE_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    event_name TEXT NOT NULL,
    year INTEGER NOT NULL,
    start_date TEXT,
    end_date TEXT,
    source TEXT DEFAULT 'vlrdevapi'
);

CREATE TABLE IF NOT EXISTS matches (
    match_id TEXT PRIMARY KEY,
    match_date TEXT,
    year INTEGER,
    event_id TEXT,
    event_name TEXT,
    stage_name TEXT,
    team1_id TEXT,
    team1_name TEXT,
    team2_id TEXT,
    team2_name TEXT,
    team1_series_score INTEGER,
    team2_series_score INTEGER,
    winner_team_id TEXT,
    source TEXT
);

CREATE TABLE IF NOT EXISTS maps (
    map_record_id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL,
    map_number INTEGER,
    map_name TEXT,
    team1_rounds INTEGER,
    team2_rounds INTEGER,
    winner_team_id TEXT,
    FOREIGN KEY(match_id) REFERENCES matches(match_id)
);

CREATE TABLE IF NOT EXISTS player_map_stats (
    stat_id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL,
    map_record_id TEXT,
    player_id TEXT,
    player_name TEXT,
    team_name TEXT,
    agent TEXT,
    acs REAL,
    kills INTEGER,
    deaths INTEGER,
    assists INTEGER,
    adr REAL,
    kast REAL,
    headshot_pct REAL,
    FOREIGN KEY(match_id) REFERENCES matches(match_id),
    FOREIGN KEY(map_record_id) REFERENCES maps(map_record_id)
);

CREATE TABLE IF NOT EXISTS team_event_results (
    result_id TEXT PRIMARY KEY,
    year INTEGER,
    event_name TEXT,
    team_name TEXT,
    final_placement INTEGER,
    qualification_scope TEXT,
    source TEXT
);

CREATE TABLE IF NOT EXISTS collection_status (
    map_record_id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    status TEXT NOT NULL,
    player_count INTEGER DEFAULT 0,
    error_message TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(match_id) REFERENCES matches(match_id)
);

CREATE INDEX IF NOT EXISTS idx_matches_event
ON matches(event_id);

CREATE INDEX IF NOT EXISTS idx_matches_year
ON matches(year);

CREATE INDEX IF NOT EXISTS idx_maps_match
ON maps(match_id);

CREATE INDEX IF NOT EXISTS idx_player_stats_map
ON player_map_stats(map_record_id);

CREATE INDEX IF NOT EXISTS idx_player_stats_player
ON player_map_stats(player_id);

CREATE INDEX IF NOT EXISTS idx_collection_status
ON collection_status(status);
"""


def initialize_database():
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)

    print(f"Database initialized: {DATABASE_PATH}")


if __name__ == "__main__":
    initialize_database()
