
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
# LOAD TOP-8 TOURNAMENT RESULTS
# ============================================================

def load_team_results(db_path=None):
    """
    Load all international top-8 tournament placements.

    Each tournament is treated independently.
    A team appearing in multiple tournaments receives
    a separate record for each tournament.
    """

    query = """
        SELECT
            ter.result_id,
            ter.year,
            ter.event_name,
            e.event_id,
            e.start_date,
            e.end_date,
            ter.team_name,
            ter.final_placement,
            ter.qualification_scope,
            ter.source
        FROM team_event_results AS ter
        LEFT JOIN events AS e
            ON e.year = ter.year
            AND e.event_name = ter.event_name
        WHERE ter.qualification_scope = 'international_top_8'
        ORDER BY
            ter.year,
            e.start_date,
            ter.event_name,
            ter.final_placement,
            ter.team_name
    """

    with get_connection(db_path) as conn:
        results = pd.read_sql_query(query, conn)

    if not results.empty:
        results["year"] = pd.to_numeric(
            results["year"], errors="coerce"
        )

        results["final_placement"] = pd.to_numeric(
            results["final_placement"], errors="coerce"
        )

    return results


# ============================================================
# OVERALL TEAM PLACEMENT SUMMARY
# ============================================================

def team_placement_summary(results=None, db_path=None):
    """
    Summarize each team's international tournament history.

    Includes every team with at least one top-8 appearance.
    """

    if results is None:
        results = load_team_results(db_path)

    if results.empty:
        return pd.DataFrame()

    summary = (
        results.groupby("team_name")
        .agg(
            appearances=("result_id", "count"),
            tournament_wins=(
                "final_placement",
                lambda x: (x == 1).sum()
            ),
            runner_up_finishes=(
                "final_placement",
                lambda x: (x == 2).sum()
            ),
            podium_finishes=(
                "final_placement",
                lambda x: (x <= 3).sum()
            ),
            top_four_finishes=(
                "final_placement",
                lambda x: (x <= 4).sum()
            ),
            average_placement=("final_placement", "mean"),
            best_placement=("final_placement", "min"),
            last_appearance=("year", "max")
        )
        .reset_index()
    )

    summary["title_rate_pct"] = (
        summary["tournament_wins"]
        / summary["appearances"] * 100
    )

    summary["podium_rate_pct"] = (
        summary["podium_finishes"]
        / summary["appearances"] * 100
    )

    summary["top_four_rate_pct"] = (
        summary["top_four_finishes"]
        / summary["appearances"] * 100
    )

    summary = summary.sort_values(
        by=[
            "tournament_wins",
            "podium_finishes",
            "average_placement",
            "appearances"
        ],
        ascending=[False, False, True, False]
    ).reset_index(drop=True)

    return summary


# ============================================================
# TEAM PERFORMANCE BY YEAR
# ============================================================

def team_year_summary(results=None, db_path=None):
    """
    Summarize tournament performance for each team per year.

    A team can appear more than once in a calendar year
    because there are three international tournaments.
    """

    if results is None:
        results = load_team_results(db_path)

    if results.empty:
        return pd.DataFrame()

    summary = (
        results.groupby(["year", "team_name"])
        .agg(
            tournament_appearances=("result_id", "count"),
            tournament_wins=(
                "final_placement",
                lambda x: (x == 1).sum()
            ),
            podium_finishes=(
                "final_placement",
                lambda x: (x <= 3).sum()
            ),
            average_placement=("final_placement", "mean"),
            best_placement=("final_placement", "min")
        )
        .reset_index()
    )

    return summary.sort_values(
        ["year", "tournament_wins", "average_placement"],
        ascending=[True, False, True]
    ).reset_index(drop=True)


# ============================================================
# TEAM PERFORMANCE IN INDIVIDUAL TOURNAMENTS
# ============================================================

def team_event_performance(results=None, db_path=None):
    """
    Combine tournament placements with match, map, and
    player statistics for each top-8 team in each event.

    Map win rate is based on maps with a recorded winner.
    Player averages are calculated from available player
    map records. Missing statistics remain excluded from
    their respective averages.
    """

    if results is None:
        results = load_team_results(db_path)

    if results.empty:
        return pd.DataFrame()

    event_ids = results["event_id"].dropna().unique().tolist()

    if not event_ids:
        return pd.DataFrame()

    placeholders = ",".join(["?"] * len(event_ids))

    with get_connection(db_path) as conn:

        matches = pd.read_sql_query(
            f"""
            SELECT
                match_id,
                event_id,
                team1_id,
                team1_name,
                team2_id,
                team2_name,
                winner_team_id
            FROM matches
            WHERE event_id IN ({placeholders})
            """,
            conn,
            params=event_ids
        )

        maps = pd.read_sql_query(
            f"""
            SELECT
                mp.map_record_id,
                mp.match_id,
                mp.map_name,
                mp.winner_team_id,
                m.event_id
            FROM maps AS mp
            JOIN matches AS m
                ON m.match_id = mp.match_id
            WHERE m.event_id IN ({placeholders})
            """,
            conn,
            params=event_ids
        )

        players = pd.read_sql_query(
            f"""
            SELECT
                p.match_id,
                p.player_name,
                p.team_name,
                p.agent,
                p.acs,
                p.adr,
                p.kast
            FROM player_map_stats AS p
            JOIN matches AS m
                ON m.match_id = p.match_id
            WHERE m.event_id IN ({placeholders})
            """,
            conn,
            params=event_ids
        )

    output = []

    for _, placement in results.iterrows():

        event_id = str(placement["event_id"])
        team_name = placement["team_name"]

        event_matches = matches[
            matches["event_id"].astype(str) == event_id
        ]

        team_matches = event_matches[
            (event_matches["team1_name"] == team_name)
            | (event_matches["team2_name"] == team_name)
        ]

        match_wins = 0
        match_losses = 0

        for _, match in team_matches.iterrows():

            if match["team1_name"] == team_name:
                team_id = match["team1_id"]
            else:
                team_id = match["team2_id"]

            winner_id = match["winner_team_id"]

            if pd.isna(team_id) or pd.isna(winner_id):
                continue

            if str(team_id) == str(winner_id):
                match_wins += 1
            else:
                match_losses += 1

        match_ids = team_matches["match_id"].astype(str).tolist()

        team_maps = maps[
            (maps["event_id"].astype(str) == event_id)
            & (maps["match_id"].astype(str).isin(match_ids))
        ]

        map_wins = 0
        map_losses = 0

        for _, map_row in team_maps.iterrows():

            if pd.isna(map_row["winner_team_id"]):
                continue

            match_info = team_matches[
                team_matches["match_id"].astype(str)
                == str(map_row["match_id"])
            ]

            if match_info.empty:
                continue

            match_info = match_info.iloc[0]

            if match_info["team1_name"] == team_name:
                team_id = match_info["team1_id"]
            else:
                team_id = match_info["team2_id"]

            if pd.isna(team_id):
                continue

            if str(team_id) == str(map_row["winner_team_id"]):
                map_wins += 1
            else:
                map_losses += 1

        team_players = players[
            (players["match_id"].astype(str).isin(match_ids))
            & (players["team_name"] == team_name)
        ]

        output.append({
            "year": placement["year"],
            "event_id": placement["event_id"],
            "event_name": placement["event_name"],
            "team_name": team_name,
            "final_placement": placement["final_placement"],

            "matches_played": len(team_matches),
            "match_wins": match_wins,
            "match_losses": match_losses,

            "maps_played": map_wins + map_losses,
            "map_wins": map_wins,
            "map_losses": map_losses,

            "player_map_records": len(team_players),
            "average_acs": team_players["acs"].mean(),
            "average_adr": team_players["adr"].mean(),
            "average_kast": team_players["kast"].mean()
        })

    performance = pd.DataFrame(output)

    if performance.empty:
        return performance

    performance["match_win_rate_pct"] = (
        performance["match_wins"]
        / performance["matches_played"].replace(0, pd.NA)
        * 100
    )

    performance["map_win_rate_pct"] = (
        performance["map_wins"]
        / performance["maps_played"].replace(0, pd.NA)
        * 100
    )

    return performance.sort_values(
        ["year", "event_name", "final_placement", "team_name"]
    ).reset_index(drop=True)


# ============================================================
# TEAM ANALYSIS DATA QUALITY
# ============================================================

def team_data_quality(results=None, performance=None, db_path=None):
    """
    Basic validation of placement and performance datasets.
    """

    if results is None:
        results = load_team_results(db_path)

    if performance is None:
        performance = team_event_performance(
            results=results,
            db_path=db_path
        )

    if results.empty:
        return {
            "placement_records": 0,
            "distinct_teams": 0,
            "distinct_events": 0,
            "events_with_eight_teams": 0,
            "events_not_having_eight_teams": 0,
            "duplicate_result_ids": 0,
            "missing_event_ids": 0
        }

    event_counts = (
        results.groupby(["year", "event_name"])
        ["team_name"]
        .nunique()
    )

    return {
        "placement_records": len(results),
        "distinct_teams": results["team_name"].nunique(),
        "distinct_events": len(event_counts),
        "events_with_eight_teams": int(
            (event_counts == 8).sum()
        ),
        "events_not_having_eight_teams": int(
            (event_counts != 8).sum()
        ),
        "duplicate_result_ids": int(
            results["result_id"].duplicated().sum()
        ),
        "missing_event_ids": int(
            results["event_id"].isna().sum()
        ),
        "performance_records": len(performance)
    }
def top_teams_by_year(results: pd.DataFrame, year: int, top_n: int = 8):
    """
    Return the top teams for a given year.

    Since each year contains three tournaments, this returns
    the top_n team-event placements across those tournaments.
    """

    if results.empty:
        return pd.DataFrame()

    subset = results[results["year"] == year].copy()

    return subset.sort_values(
        ["final_placement", "event_name", "team_name"]
    ).head(top_n).reset_index(drop=True)