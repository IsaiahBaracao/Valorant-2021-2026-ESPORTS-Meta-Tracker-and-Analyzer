
"""VALORANT Pro Meta Tracker - Player Analysis

Analyzes player performance across international tournament
top-eight teams from 2021-2026.

Player identity:
- Player name + team name for team-specific performance.
- Player name alone for career-level comparisons.

The module does not modify the database.
"""

import sqlite3
import pandas as pd

from src.database import DATABASE_PATH


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_connection(db_path=None):
    """Open a connection to the SQLite database."""
    path = db_path or DATABASE_PATH
    return sqlite3.connect(path)


# ============================================================
# LOAD PLAYER DATA
# ============================================================

def load_player_data(db_path=None, top8_only=True):
    """
    Load player-map statistics with event, match, and map details.

    By default, only players belonging to teams that finished
    in the top eight of each international tournament are loaded.
    """

    query = """
        SELECT
            p.stat_id,
            p.player_id,
            p.player_name,
            p.team_name,
            p.agent,

            p.acs,
            p.kills,
            p.deaths,
            p.assists,
            p.adr,
            p.kast,
            p.headshot_pct,

            p.match_id,
            p.map_record_id,

            mp.map_number,
            mp.map_name,
            mp.team1_rounds,
            mp.team2_rounds,
            mp.winner_team_id,

            m.year,
            m.event_id,
            m.event_name,
            m.match_date,
            m.stage_name,
            m.team1_id,
            m.team1_name,
            m.team2_id,
            m.team2_name,
            m.winner_team_id AS match_winner_team_id,

            CASE
                WHEN p.team_name = m.team1_name
                    THEN m.team1_id
                WHEN p.team_name = m.team2_name
                    THEN m.team2_id
                ELSE NULL
            END AS player_team_id,

            ter.final_placement,

            CASE
                WHEN ter.result_id IS NOT NULL THEN 1
                ELSE 0
            END AS is_top8

        FROM player_map_stats p

        INNER JOIN maps mp
            ON p.map_record_id = mp.map_record_id

        INNER JOIN matches m
            ON p.match_id = m.match_id

        LEFT JOIN team_event_results ter
            ON m.year = ter.year
            AND m.event_name = ter.event_name
            AND p.team_name = ter.team_name

        ORDER BY
            m.year,
            m.event_name,
            p.player_name,
            mp.map_number
    """

    with get_connection(db_path) as conn:
        data = pd.read_sql_query(query, conn)

    if data.empty:
        return data

    # Convert numeric columns.
    numeric_columns = [
        "year",
        "map_number",
        "acs",
        "kills",
        "deaths",
        "assists",
        "adr",
        "kast",
        "headshot_pct",
        "team1_rounds",
        "team2_rounds",
        "final_placement",
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="coerce"
        )

    # Identify whether the player's team won the map.
    data["won_map"] = pd.Series(
        pd.NA,
        index=data.index,
        dtype="boolean"
    )

    valid_winner = (
        data["player_team_id"].notna()
        & data["winner_team_id"].notna()
    )

    data.loc[valid_winner, "won_map"] = (
        data.loc[valid_winner, "player_team_id"]
        == data.loc[valid_winner, "winner_team_id"]
    )

    # Apply the top-eight filter.
    if top8_only:
        data = data[data["is_top8"] == 1].copy()

    return data.reset_index(drop=True)


# ============================================================
# PLAYER LEADERBOARD
# ============================================================

def player_leaderboard(
    player_stats: pd.DataFrame,
    metric: str = "acs",
    min_maps: int = 5
):
    """
    Rank players by a selected performance metric.

    Players are identified using player_name + team_name.
    """

    if player_stats.empty or metric not in player_stats.columns:
        return pd.DataFrame()

    data = player_stats.copy()

    data[metric] = pd.to_numeric(
        data[metric],
        errors="coerce"
    )

    result = (
        data.groupby(
            ["player_name", "team_name"],
            dropna=False
        )
        .agg(
            maps_played=("player_name", "size"),
            maps_with_metric=(metric, "count"),
            average=(metric, "mean"),
            median=(metric, "median"),
            standard_deviation=(metric, "std"),
            best_performance=(metric, "max"),
            lowest_performance=(metric, "min")
        )
        .reset_index()
    )

    result = result[
        (result["maps_played"] >= min_maps)
        & (result["maps_with_metric"] > 0)
    ]

    return result.sort_values(
        ["average", "maps_with_metric"],
        ascending=[False, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER CAREER SUMMARY
# ============================================================

def player_career_summary(
    player_stats: pd.DataFrame,
    min_maps: int = 5
):
    """
    Combine a player's records across different teams.

    Player name alone is used as the career identifier.
    """

    if player_stats.empty:
        return pd.DataFrame()

    data = player_stats.copy()

    result = (
        data.groupby("player_name", dropna=False)
        .agg(
            maps_played=("player_name", "size"),
            teams_played=("team_name", "nunique"),
            tournaments_played=("event_id", "nunique"),
            years_active=("year", "nunique"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            average_kills=("kills", "mean"),
            average_deaths=("deaths", "mean"),
            average_assists=("assists", "mean"),
            average_headshot_pct=("headshot_pct", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count")
        )
        .reset_index()
    )

    result["map_win_rate_pct"] = (
        result["map_wins"]
        / result["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    result = result[result["maps_played"] >= min_maps]

    return result.sort_values(
        ["average_acs", "maps_played"],
        ascending=[False, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER CONSISTENCY
# ============================================================

def player_consistency(
    player_stats: pd.DataFrame,
    min_maps: int = 5
):
    """
    Measure player consistency using standard deviation.

    Lower standard deviation means less variation in the
    selected metric across the player's recorded maps.
    """

    if player_stats.empty:
        return pd.DataFrame()

    metrics = [
        "acs",
        "adr",
        "kast",
        "kills",
        "deaths",
        "assists",
        "headshot_pct"
    ]

    available_metrics = [
        metric for metric in metrics
        if metric in player_stats.columns
    ]

    result = (
        player_stats.groupby(
            ["player_name", "team_name"],
            dropna=False
        )
        .agg(
            maps_played=("player_name", "size"),
            **{
                f"average_{metric}": (metric, "mean")
                for metric in available_metrics
            },
            **{
                f"std_{metric}": (metric, "std")
                for metric in available_metrics
            }
        )
        .reset_index()
    )

    result = result[result["maps_played"] >= min_maps]

    return result.sort_values(
        "std_acs",
        ascending=True
    ).reset_index(drop=True)


# ============================================================
# PLAYER YEARLY PERFORMANCE
# ============================================================

def player_year_summary(
    player_stats: pd.DataFrame,
    min_maps: int = 3
):
    """Summarize player performance by year and team."""

    if player_stats.empty:
        return pd.DataFrame()

    result = (
        player_stats.groupby(
            ["year", "player_name", "team_name"],
            dropna=False
        )
        .agg(
            maps_played=("player_name", "size"),
            tournaments_played=("event_id", "nunique"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            average_kills=("kills", "mean"),
            average_deaths=("deaths", "mean"),
            average_assists=("assists", "mean"),
            average_headshot_pct=("headshot_pct", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count")
        )
        .reset_index()
    )

    result["map_win_rate_pct"] = (
        result["map_wins"]
        / result["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    result = result[result["maps_played"] >= min_maps]

    return result.sort_values(
        ["year", "average_acs"],
        ascending=[True, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER TOURNAMENT PERFORMANCE
# ============================================================

def player_event_summary(
    player_stats: pd.DataFrame,
    min_maps: int = 2
):
    """Summarize player performance within each tournament."""

    if player_stats.empty:
        return pd.DataFrame()

    result = (
        player_stats.groupby(
            [
                "year",
                "event_id",
                "event_name",
                "player_name",
                "team_name"
            ],
            dropna=False
        )
        .agg(
            maps_played=("player_name", "size"),
            agents_used=("agent", "nunique"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            average_kills=("kills", "mean"),
            average_deaths=("deaths", "mean"),
            average_assists=("assists", "mean"),
            average_headshot_pct=("headshot_pct", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count")
        )
        .reset_index()
    )

    result["map_win_rate_pct"] = (
        result["map_wins"]
        / result["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    result = result[result["maps_played"] >= min_maps]

    return result.sort_values(
        ["year", "event_name", "average_acs"],
        ascending=[True, True, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER AGENT PERFORMANCE
# ============================================================

def player_agent_summary(
    player_stats: pd.DataFrame,
    min_picks: int = 3
):
    """Analyze each player's performance on individual agents."""

    if player_stats.empty:
        return pd.DataFrame()

    data = player_stats.dropna(
        subset=["player_name", "agent"]
    ).copy()

    result = (
        data.groupby(
            ["player_name", "team_name", "agent"],
            dropna=False
        )
        .agg(
            picks=("agent", "size"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            average_kills=("kills", "mean"),
            average_deaths=("deaths", "mean"),
            average_assists=("assists", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            picks_with_result=("won_map", "count")
        )
        .reset_index()
    )

    result["map_win_rate_pct"] = (
        result["map_wins"]
        / result["picks_with_result"].replace(0, pd.NA)
        * 100
    )

    result = result[result["picks"] >= min_picks]

    return result.sort_values(
        ["player_name", "average_acs"],
        ascending=[True, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER MAP PERFORMANCE
# ============================================================

def player_map_summary(
    player_stats: pd.DataFrame,
    min_maps: int = 2
):
    """Analyze player performance on individual maps."""

    if player_stats.empty:
        return pd.DataFrame()

    result = (
        player_stats.groupby(
            [
                "player_name",
                "team_name",
                "map_name"
            ],
            dropna=False
        )
        .agg(
            maps_played=("player_name", "size"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            average_kills=("kills", "mean"),
            average_deaths=("deaths", "mean"),
            average_assists=("assists", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count")
        )
        .reset_index()
    )

    result["map_win_rate_pct"] = (
        result["map_wins"]
        / result["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    result = result[result["maps_played"] >= min_maps]

    return result.sort_values(
        ["player_name", "average_acs"],
        ascending=[True, False]
    ).reset_index(drop=True)


# ============================================================
# PLAYER DATA QUALITY
# ============================================================

def player_data_quality(player_stats: pd.DataFrame):
    """Check the completeness and consistency of player data."""

    if player_stats.empty:
        return {
            "total_records": 0,
            "distinct_players": 0,
            "distinct_player_team_pairs": 0,
            "missing_player_names": 0,
            "missing_team_names": 0,
            "missing_agents": 0,
            "missing_acs": 0,
            "missing_adr": 0,
            "missing_kast": 0,
            "missing_kills": 0,
            "missing_deaths": 0,
            "missing_assists": 0,
            "duplicate_player_map_records": 0,
            "unmatched_player_teams": 0,
            "missing_map_results": 0
        }

    data = player_stats.copy()

    duplicate_count = 0

    if {"player_name", "team_name", "map_record_id"}.issubset(
        data.columns
    ):
        duplicate_count = int(
            data.duplicated(
                subset=[
                    "player_name",
                    "team_name",
                    "map_record_id"
                ]
            ).sum()
        )

    return {
        "total_records": len(data),

        "distinct_players": data["player_name"].nunique(),

        "distinct_player_team_pairs": data[
            ["player_name", "team_name"]
        ].drop_duplicates().shape[0],

        "missing_player_names": int(
            data["player_name"].isna().sum()
        ),

        "missing_team_names": int(
            data["team_name"].isna().sum()
        ),

        "missing_agents": int(
            data["agent"].isna().sum()
        ),

        "missing_acs": int(
            data["acs"].isna().sum()
        ),

        "missing_adr": int(
            data["adr"].isna().sum()
        ),

        "missing_kast": int(
            data["kast"].isna().sum()
        ),

        "missing_kills": int(
            data["kills"].isna().sum()
        ),

        "missing_deaths": int(
            data["deaths"].isna().sum()
        ),

        "missing_assists": int(
            data["assists"].isna().sum()
        ),

        "duplicate_player_map_records": duplicate_count,

        "unmatched_player_teams": int(
            data["player_team_id"].isna().sum()
        ),

        "missing_map_results": int(
            data["won_map"].isna().sum()
        )
    }


# ============================================================
# COMPLETE PLAYER ANALYSIS
# ============================================================

def run_player_analysis(db_path=None, top8_only=True):
    """
    Load player data and generate all player analysis tables.

    Returns a dictionary containing the source data,
    analysis results, and data quality report.
    """

    data = load_player_data(
        db_path=db_path,
        top8_only=top8_only
    )

    if data.empty:
        return {
            "player_data": data,
            "leaderboard_acs": pd.DataFrame(),
            "leaderboard_adr": pd.DataFrame(),
            "leaderboard_kast": pd.DataFrame(),
            "career_summary": pd.DataFrame(),
            "consistency": pd.DataFrame(),
            "year_summary": pd.DataFrame(),
            "event_summary": pd.DataFrame(),
            "agent_summary": pd.DataFrame(),
            "map_summary": pd.DataFrame(),
            "data_quality": player_data_quality(data)
        }

    return {
        "player_data": data,

        "leaderboard_acs": player_leaderboard(
            data, "acs", min_maps=5
        ),

        "leaderboard_adr": player_leaderboard(
            data, "adr", min_maps=5
        ),

        "leaderboard_kast": player_leaderboard(
            data, "kast", min_maps=5
        ),

        "career_summary": player_career_summary(data),

        "consistency": player_consistency(data),

        "year_summary": player_year_summary(data),

        "event_summary": player_event_summary(data),

        "agent_summary": player_agent_summary(data),

        "map_summary": player_map_summary(data),

        "data_quality": player_data_quality(data)
    }
