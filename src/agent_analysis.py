
"""Agent meta analysis for the VALORANT Pro Meta Tracker."""

import sqlite3
import pandas as pd


# ============================================================
# DATABASE LOADER
# ============================================================

def load_agent_data(db_path=None, top8_only=True):
    """
    Load player statistics with map, match, event, and winner data.

    By default, only teams with a recorded top-eight placement
    in the corresponding international tournament are included.

    Set top8_only=False to load the complete historical dataset.

    Team qualification is matched using:
        year + event_name + team_name

    This is necessary because team_event_results does not
    currently contain an event_id column.
    """

    if db_path is None:
        try:
            from .database import DATABASE_PATH
        except ImportError:
            from database import DATABASE_PATH

        db_path = DATABASE_PATH

    query = """
        SELECT
            p.stat_id,
            p.match_id,
            p.map_record_id,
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

            m.year,
            m.event_id,
            m.event_name,
            m.team1_id,
            m.team1_name,
            m.team2_id,
            m.team2_name,

            mp.map_name,
            mp.winner_team_id,

            CASE
                WHEN p.team_name = m.team1_name
                    THEN m.team1_id
                WHEN p.team_name = m.team2_name
                    THEN m.team2_id
                ELSE NULL
            END AS player_team_id,

            ter.final_placement,

            CASE
                WHEN ter.result_id IS NOT NULL
                    THEN 1
                ELSE 0
            END AS is_top8

        FROM player_map_stats AS p

        JOIN maps AS mp
            ON p.map_record_id = mp.map_record_id

        JOIN matches AS m
            ON p.match_id = m.match_id

        LEFT JOIN team_event_results AS ter
            ON ter.year = m.year
            AND ter.event_name = m.event_name
            AND ter.team_name = p.team_name
            AND ter.qualification_scope = 'international_top_8'
    """

    with sqlite3.connect(db_path) as connection:
        data = pd.read_sql_query(query, connection)

    # Determine whether each player's team won the map.

    data["won_map"] = pd.Series(
        pd.NA,
        index=data.index,
        dtype="boolean"
    )

    valid_results = (
        data["player_team_id"].notna()
        & data["winner_team_id"].notna()
    )

    data.loc[valid_results, "won_map"] = (
        data.loc[valid_results, "player_team_id"]
        == data.loc[valid_results, "winner_team_id"]
    )

    # Preserve the full dataset in SQLite.
    # Filtering happens only in this returned DataFrame.

    if top8_only:
        data = data[data["is_top8"] == 1].copy()

    return data.reset_index(drop=True)


# ============================================================
# OVERALL AGENT SUMMARY
# ============================================================

def agent_summary(player_stats: pd.DataFrame, min_picks: int = 5):
    """Overall agent statistics for the supplied dataset."""

    if player_stats.empty or "agent" not in player_stats.columns:
        return pd.DataFrame()

    data = player_stats.dropna(subset=["agent"]).copy()

    summary = data.groupby("agent", as_index=False).agg(
        picks=("agent", "size"),
        average_acs=("acs", "mean"),
        average_adr=("adr", "mean"),
        average_kast=("kast", "mean"),
    )

    total = summary["picks"].sum()

    summary["pick_rate_pct"] = (
        summary["picks"] / total * 100 if total else 0
    )

    if "won_map" in data.columns:
        win_data = data.dropna(subset=["won_map"])

        wins = win_data.groupby("agent")["won_map"].agg(
            map_wins="sum",
            picks_with_result="count"
        )

        summary = summary.merge(
            wins,
            on="agent",
            how="left"
        )

        summary["map_wins"] = (
            summary["map_wins"].fillna(0).astype(int)
        )

        summary["map_win_rate_pct"] = (
            summary["map_wins"]
            / summary["picks_with_result"]
            * 100
        )

    return (
        summary[summary["picks"] >= min_picks]
        .sort_values("picks", ascending=False)
        .reset_index(drop=True)
    )


# ============================================================
# AGENT ANALYSIS BY YEAR
# ============================================================

def agent_year_summary(
    player_stats: pd.DataFrame,
    min_picks: int = 5
):
    """Agent pick rates and performance grouped by year."""

    if player_stats.empty:
        return pd.DataFrame()

    required = {"agent", "year"}

    if not required.issubset(player_stats.columns):
        return pd.DataFrame()

    data = player_stats.dropna(
        subset=["agent", "year"]
    ).copy()

    result = data.groupby(
        ["year", "agent"],
        as_index=False
    ).agg(
        picks=("agent", "size"),
        average_acs=("acs", "mean"),
        average_adr=("adr", "mean"),
        average_kast=("kast", "mean"),
    )

    yearly_totals = result.groupby(
        "year"
    )["picks"].transform("sum")

    result["pick_rate_pct"] = (
        result["picks"] / yearly_totals * 100
    )

    if "won_map" in data.columns:
        win_data = data.dropna(subset=["won_map"])

        wins = win_data.groupby(
            ["year", "agent"]
        )["won_map"].agg(
            map_wins="sum",
            picks_with_result="count"
        ).reset_index()

        result = result.merge(
            wins,
            on=["year", "agent"],
            how="left"
        )

        result["map_win_rate_pct"] = (
            result["map_wins"]
            / result["picks_with_result"]
            * 100
        )

    return (
        result[result["picks"] >= min_picks]
        .sort_values(
            ["year", "picks"],
            ascending=[True, False]
        )
        .reset_index(drop=True)
    )


# ============================================================
# AGENT ANALYSIS BY TOURNAMENT
# ============================================================

def agent_event_summary(
    player_stats: pd.DataFrame,
    min_picks: int = 5
):
    """Agent statistics grouped by individual tournament."""

    if player_stats.empty:
        return pd.DataFrame()

    required = {"agent", "event_name", "year"}

    if not required.issubset(player_stats.columns):
        return pd.DataFrame()

    data = player_stats.dropna(
        subset=["agent", "event_name", "year"]
    ).copy()

    result = data.groupby(
        ["year", "event_name", "agent"],
        as_index=False
    ).agg(
        picks=("agent", "size"),
        average_acs=("acs", "mean"),
        average_adr=("adr", "mean"),
        average_kast=("kast", "mean"),
    )

    event_totals = result.groupby(
        ["year", "event_name"]
    )["picks"].transform("sum")

    result["pick_rate_pct"] = (
        result["picks"] / event_totals * 100
    )

    if "won_map" in data.columns:
        win_data = data.dropna(subset=["won_map"])

        wins = win_data.groupby(
            ["year", "event_name", "agent"]
        )["won_map"].agg(
            map_wins="sum",
            picks_with_result="count"
        ).reset_index()

        result = result.merge(
            wins,
            on=["year", "event_name", "agent"],
            how="left"
        )

        result["map_win_rate_pct"] = (
            result["map_wins"]
            / result["picks_with_result"]
            * 100
        )

    return (
        result[result["picks"] >= min_picks]
        .sort_values(
            ["year", "event_name", "picks"],
            ascending=[True, True, False]
        )
        .reset_index(drop=True)
    )


# ============================================================
# AGENT ANALYSIS BY MAP
# ============================================================

def agent_map_summary(
    player_stats: pd.DataFrame,
    min_picks: int = 3
):
    """Agent statistics grouped by actual map name."""

    if player_stats.empty:
        return pd.DataFrame()

    required = {"agent", "map_name"}

    if not required.issubset(player_stats.columns):
        return pd.DataFrame()

    data = player_stats.dropna(
        subset=["agent", "map_name"]
    ).copy()

    result = data.groupby(
        ["map_name", "agent"],
        as_index=False
    ).agg(
        picks=("agent", "size"),
        average_acs=("acs", "mean"),
        average_adr=("adr", "mean"),
        average_kast=("kast", "mean"),
    )

    map_totals = result.groupby(
        "map_name"
    )["picks"].transform("sum")

    result["pick_rate_pct"] = (
        result["picks"] / map_totals * 100
    )

    if "won_map" in data.columns:
        win_data = data.dropna(subset=["won_map"])

        wins = win_data.groupby(
            ["map_name", "agent"]
        )["won_map"].agg(
            map_wins="sum",
            picks_with_result="count"
        ).reset_index()

        result = result.merge(
            wins,
            on=["map_name", "agent"],
            how="left"
        )

        result["map_win_rate_pct"] = (
            result["map_wins"]
            / result["picks_with_result"]
            * 100
        )

    return (
        result[result["picks"] >= min_picks]
        .sort_values(
            ["map_name", "picks"],
            ascending=[True, False]
        )
        .reset_index(drop=True)
    )


# ============================================================
# DATA QUALITY SUMMARY
# ============================================================

def agent_data_quality(player_stats: pd.DataFrame):
    """Report missing agent and map-result information."""

    if player_stats.empty:
        return {}

    total = len(player_stats)

    valid_agents = player_stats["agent"].notna().sum()

    if "won_map" in player_stats.columns:
        valid_results = player_stats["won_map"].notna().sum()
    else:
        valid_results = 0

    if "is_top8" in player_stats.columns:
        top8_records = player_stats["is_top8"].sum()
    else:
        top8_records = None

    return {
        "total_player_records": int(total),
        "valid_agent_records": int(valid_agents),
        "missing_agent_records": int(total - valid_agents),
        "records_with_map_results": int(valid_results),
        "records_without_map_results": int(total - valid_results),
        "top8_player_records": (
            int(top8_records)
            if top8_records is not None
            else None
        ),
    }
