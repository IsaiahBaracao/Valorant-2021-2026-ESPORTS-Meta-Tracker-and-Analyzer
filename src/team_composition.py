
import sqlite3
import pandas as pd

from src.database import DATABASE_PATH


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_connection(db_path=None):
    path = db_path if db_path is not None else DATABASE_PATH
    return sqlite3.connect(str(path))


# ============================================================
# LOAD TEAM COMPOSITION DATA
# ============================================================

def load_team_composition_data(db_path=None, top8_only=True):
    """
    Load player-map records with team, event, map, and result data.

    By default, only teams that finished in the top 8 of each
    international tournament are included.

    Set top8_only=False to include every team.
    """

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
            p.adr,
            p.kast,

            mp.map_name,
            mp.winner_team_id,

            m.year,
            m.event_id,
            m.event_name,
            m.team1_id,
            m.team1_name,
            m.team2_id,
            m.team2_name,

            ter.final_placement,
            ter.result_id,

            CASE
                WHEN ter.result_id IS NOT NULL THEN 1
                ELSE 0
            END AS is_top8

        FROM player_map_stats AS p

        JOIN maps AS mp
            ON mp.map_record_id = p.map_record_id

        JOIN matches AS m
            ON m.match_id = p.match_id

        LEFT JOIN team_event_results AS ter
            ON ter.year = m.year
            AND ter.event_name = m.event_name
            AND ter.team_name = p.team_name
            AND ter.qualification_scope = 'international_top_8'

        ORDER BY
            m.year,
            m.event_name,
            m.match_id,
            mp.map_record_id,
            p.team_name,
            p.player_name
    """

    with get_connection(db_path) as conn:
        data = pd.read_sql_query(query, conn)

    if data.empty:
        return data

    data["year"] = pd.to_numeric(
        data["year"], errors="coerce"
    )

    data["final_placement"] = pd.to_numeric(
        data["final_placement"], errors="coerce"
    )

    data["is_top8"] = data["is_top8"].astype(int)

    # Determine which team each player belongs to.
    data["player_team_id"] = None

    team1_mask = data["team_name"] == data["team1_name"]
    team2_mask = data["team_name"] == data["team2_name"]

    data.loc[team1_mask, "player_team_id"] = (
        data.loc[team1_mask, "team1_id"]
    )

    data.loc[team2_mask, "player_team_id"] = (
        data.loc[team2_mask, "team2_id"]
    )

    # Determine whether the player's team won the map.
    data["won_map"] = pd.Series(
        pd.NA, index=data.index, dtype="boolean"
    )

    valid_result = (
        data["player_team_id"].notna()
        & data["winner_team_id"].notna()
    )

    data.loc[valid_result, "won_map"] = (
        data.loc[valid_result, "player_team_id"].astype(str)
        == data.loc[valid_result, "winner_team_id"].astype(str)
    )

    if top8_only:
        data = data[data["is_top8"] == 1].copy()

    return data.reset_index(drop=True)


# ============================================================
# BUILD FIVE-PLAYER TEAM LINEUPS
# ============================================================

def load_team_lineups(data=None, db_path=None, top8_only=True):
    """
    Build one record for each team's lineup on each map.

    A valid composition requires:
        - Exactly five player records.
        - Five non-missing agent selections.
        - Five distinct players.

    Agent order does not matter when identifying a composition.
    """

    if data is None:
        data = load_team_composition_data(
            db_path=db_path,
            top8_only=top8_only
        )

    if data.empty:
        return pd.DataFrame()

    group_columns = [
        "year",
        "event_id",
        "event_name",
        "match_id",
        "map_record_id",
        "map_name",
        "team_name",
        "final_placement",
        "is_top8"
    ]

    lineups = []

    for keys, group in data.groupby(
        group_columns,
        dropna=False,
        sort=False
    ):

        (
            year,
            event_id,
            event_name,
            match_id,
            map_record_id,
            map_name,
            team_name,
            final_placement,
            is_top8
        ) = keys

        valid_agents = (
            group["agent"]
            .dropna()
            .astype(str)
            .str.strip()
        )

        valid_agents = valid_agents[
            valid_agents != ""
        ]

        agents = tuple(sorted(valid_agents.tolist()))

        player_count = len(group)

        distinct_players = group["player_name"].nunique(
            dropna=True
        )

        agent_count = len(agents)

        valid_composition = (
            player_count == 5
            and distinct_players == 5
            and agent_count == 5
        )

        won_map_values = group["won_map"].dropna().unique()

        if len(won_map_values) == 1:
            won_map = bool(won_map_values[0])
        else:
            won_map = pd.NA

        lineups.append({
            "year": year,
            "event_id": event_id,
            "event_name": event_name,
            "match_id": match_id,
            "map_record_id": map_record_id,
            "map_name": map_name,
            "team_name": team_name,
            "final_placement": final_placement,
            "is_top8": is_top8,

            "player_count": player_count,
            "distinct_players": distinct_players,
            "agent_count": agent_count,

            "composition": agents,
            "composition_name": " / ".join(agents),

            "valid_composition": valid_composition,
            "won_map": won_map,

            "average_acs": group["acs"].mean(),
            "average_adr": group["adr"].mean(),
            "average_kast": group["kast"].mean()
        })

    return pd.DataFrame(lineups)


# ============================================================
# AGENT USAGE BY TEAM
# ============================================================

def agent_usage_by_team(data=None, db_path=None, top8_only=True):
    """
    Calculate how frequently each team selects each agent.

    Pick rate is calculated within each team's total valid
    agent selections.
    """

    if data is None:
        data = load_team_composition_data(
            db_path=db_path,
            top8_only=top8_only
        )

    if data.empty:
        return pd.DataFrame()

    valid = data.dropna(
        subset=["agent", "team_name"]
    ).copy()

    valid["agent"] = valid["agent"].astype(str).str.strip()

    valid = valid[valid["agent"] != ""]

    if valid.empty:
        return pd.DataFrame()

    summary = (
        valid.groupby(["team_name", "agent"])
        .agg(
            picks=("agent", "size"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            picks_with_result=("won_map", "count")
        )
        .reset_index()
    )

    team_totals = (
        summary.groupby("team_name")["picks"]
        .sum()
        .rename("team_total_picks")
    )

    summary = summary.merge(
        team_totals,
        on="team_name"
    )

    summary["pick_rate_pct"] = (
        summary["picks"]
        / summary["team_total_picks"]
        * 100
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["picks_with_result"].replace(0, pd.NA)
        * 100
    )

    return summary.sort_values(
        ["team_name", "picks"],
        ascending=[True, False]
    ).reset_index(drop=True)


# ============================================================
# AGENT USAGE BY TEAM AND EVENT
# ============================================================

def agent_usage_by_event(data=None, db_path=None, top8_only=True):
    """
    Analyze agent usage for each team in each tournament.
    """

    if data is None:
        data = load_team_composition_data(
            db_path=db_path,
            top8_only=top8_only
        )

    if data.empty:
        return pd.DataFrame()

    valid = data.dropna(
        subset=["agent", "team_name", "event_id"]
    ).copy()

    valid["agent"] = valid["agent"].astype(str).str.strip()

    valid = valid[valid["agent"] != ""]

    if valid.empty:
        return pd.DataFrame()

    group_columns = [
        "year",
        "event_id",
        "event_name",
        "team_name",
        "agent"
    ]

    summary = (
        valid.groupby(group_columns)
        .agg(
            picks=("agent", "size"),
            average_acs=("acs", "mean"),
            average_adr=("adr", "mean"),
            average_kast=("kast", "mean"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            picks_with_result=("won_map", "count")
        )
        .reset_index()
    )

    event_totals = (
        summary.groupby(
            ["year", "event_id", "team_name"]
        )["picks"]
        .sum()
        .rename("team_event_total_picks")
        .reset_index()
    )

    summary = summary.merge(
        event_totals,
        on=["year", "event_id", "team_name"]
    )

    summary["pick_rate_pct"] = (
        summary["picks"]
        / summary["team_event_total_picks"]
        * 100
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["picks_with_result"].replace(0, pd.NA)
        * 100
    )

    return summary.sort_values(
        ["year", "event_name", "team_name", "picks"],
        ascending=[True, True, True, False]
    ).reset_index(drop=True)


# ============================================================
# OVERALL COMPOSITION SUMMARY
# ============================================================

def composition_summary(lineups=None, db_path=None,
                        top8_only=True, min_maps=1):
    """
    Rank five-agent compositions by frequency and map results.

    Only valid five-player compositions are included.
    """

    if lineups is None:
        lineups = load_team_lineups(
            db_path=db_path,
            top8_only=top8_only
        )

    if lineups.empty:
        return pd.DataFrame()

    valid = lineups[
        lineups["valid_composition"] == True
    ].copy()

    if valid.empty:
        return pd.DataFrame()

    summary = (
        valid.groupby("composition_name")
        .agg(
            maps_used=("map_record_id", "count"),
            teams_using=("team_name", "nunique"),
            tournament_count=("event_id", "nunique"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count"),
            average_acs=("average_acs", "mean"),
            average_adr=("average_adr", "mean"),
            average_kast=("average_kast", "mean")
        )
        .reset_index()
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    summary = summary[
        summary["maps_used"] >= min_maps
    ]

    return summary.sort_values(
        ["maps_used", "map_win_rate_pct"],
        ascending=[False, False]
    ).reset_index(drop=True)


# ============================================================
# COMPOSITION PERFORMANCE BY MAP
# ============================================================

def map_composition_summary(lineups=None, db_path=None,
                            top8_only=True, min_maps=1):
    """
    Analyze five-agent compositions separately on each map.
    """

    if lineups is None:
        lineups = load_team_lineups(
            db_path=db_path,
            top8_only=top8_only
        )

    if lineups.empty:
        return pd.DataFrame()

    valid = lineups[
        lineups["valid_composition"] == True
    ].copy()

    if valid.empty:
        return pd.DataFrame()

    summary = (
        valid.groupby(["map_name", "composition_name"])
        .agg(
            maps_used=("map_record_id", "count"),
            teams_using=("team_name", "nunique"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count")
        )
        .reset_index()
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    summary = summary[
        summary["maps_used"] >= min_maps
    ]

    return summary.sort_values(
        ["map_name", "maps_used", "map_win_rate_pct"],
        ascending=[True, False, False]
    ).reset_index(drop=True)


# ============================================================
# COMPOSITION PERFORMANCE BY TEAM
# ============================================================

def team_composition_summary(lineups=None, db_path=None,
                             top8_only=True, min_maps=1):
    """
    Analyze which compositions each team uses and how
    those compositions perform.
    """

    if lineups is None:
        lineups = load_team_lineups(
            db_path=db_path,
            top8_only=top8_only
        )

    if lineups.empty:
        return pd.DataFrame()

    valid = lineups[
        lineups["valid_composition"] == True
    ].copy()

    if valid.empty:
        return pd.DataFrame()

    summary = (
        valid.groupby(["team_name", "composition_name"])
        .agg(
            maps_used=("map_record_id", "count"),
            tournaments_used=("event_id", "nunique"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count"),
            average_acs=("average_acs", "mean"),
            average_adr=("average_adr", "mean"),
            average_kast=("average_kast", "mean")
        )
        .reset_index()
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    summary = summary[
        summary["maps_used"] >= min_maps
    ]

    return summary.sort_values(
        ["team_name", "maps_used"],
        ascending=[True, False]
    ).reset_index(drop=True)


# ============================================================
# TEAM COMPOSITION BY TOURNAMENT
# ============================================================

def team_event_composition_summary(lineups=None, db_path=None,
                                   top8_only=True, min_maps=1):
    """
    Analyze compositions used by each team in each tournament.
    """

    if lineups is None:
        lineups = load_team_lineups(
            db_path=db_path,
            top8_only=top8_only
        )

    if lineups.empty:
        return pd.DataFrame()

    valid = lineups[
        lineups["valid_composition"] == True
    ].copy()

    if valid.empty:
        return pd.DataFrame()

    group_columns = [
        "year",
        "event_id",
        "event_name",
        "team_name",
        "composition_name"
    ]

    summary = (
        valid.groupby(group_columns)
        .agg(
            maps_used=("map_record_id", "count"),
            map_wins=("won_map", lambda x: x.eq(True).sum()),
            maps_with_result=("won_map", "count"),
            average_acs=("average_acs", "mean"),
            average_adr=("average_adr", "mean"),
            average_kast=("average_kast", "mean")
        )
        .reset_index()
    )

    summary["map_win_rate_pct"] = (
        summary["map_wins"]
        / summary["maps_with_result"].replace(0, pd.NA)
        * 100
    )

    summary = summary[
        summary["maps_used"] >= min_maps
    ]

    return summary.sort_values(
        ["year", "event_name", "team_name", "maps_used"],
        ascending=[True, True, True, False]
    ).reset_index(drop=True)


# ============================================================
# TEAM COMPOSITION DATA QUALITY
# ============================================================

def composition_data_quality(data=None, lineups=None,
                             db_path=None, top8_only=True):
    """
    Validate player records and five-player compositions.
    """

    if data is None:
        data = load_team_composition_data(
            db_path=db_path,
            top8_only=top8_only
        )

    if lineups is None:
        lineups = load_team_lineups(
            data=data
        )

    if data.empty:
        return {
            "player_map_records": 0,
            "distinct_maps": 0,
            "distinct_teams": 0,
            "missing_agents": 0,
            "lineup_records": 0,
            "valid_compositions": 0,
            "invalid_compositions": 0,
            "duplicate_lineup_keys": 0
        }

    if lineups.empty:
        valid_count = 0
        invalid_count = 0
        duplicate_count = 0
    else:
        valid_count = int(
            lineups["valid_composition"].sum()
        )

        invalid_count = int(
            (~lineups["valid_composition"]).sum()
        )

        duplicate_count = int(
            lineups.duplicated(
                subset=["map_record_id", "team_name"]
            ).sum()
        )

    return {
        "player_map_records": len(data),
        "distinct_maps": data["map_record_id"].nunique(),
        "distinct_teams": data["team_name"].nunique(),
        "missing_agents": int(data["agent"].isna().sum()),
        "lineup_records": len(lineups),
        "valid_compositions": valid_count,
        "invalid_compositions": invalid_count,
        "duplicate_lineup_keys": duplicate_count
    }

