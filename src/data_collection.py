
import argparse
import hashlib
import sqlite3
import time
import traceback
from datetime import datetime

import vlrdevapi

from config import DATABASE_PATH


# ============================================================
# INTERNATIONAL TOURNAMENT INVENTORY
# ============================================================

EVENTS = {
    2021: [353, 466, 449],
    2022: [926, 1014, 1015],
    2023: [1188, 1494, 1657],
    2024: [1921, 1999, 2097],
    2025: [2281, 2282, 2283],
    2026: [2760, 2765, 2766],
}

REQUEST_DELAY = 1.0
SERIES_DELAY = 0.5

EXPECTED_PLAYERS_PER_MAP = 10


# ============================================================
# MAPS REQUIRING TARGETED RECOVERY
# ============================================================

INCOMPLETE_MAPS = [
    {
        "series_id": 321373,
        "game_id": 164449,
        "event_id": 1921,
    },
    {
        "series_id": 359463,
        "game_id": 174782,
        "event_id": 1999,
    },
    {
        "series_id": 450589,
        "game_id": 203837,
        "event_id": 2281,
    },
]


# ============================================================
# DATABASE HELPERS
# ============================================================

def get_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def to_number(value):
    """Convert API values to numeric values safely."""

    if value is None:
        return None

    if isinstance(value, (int, float)):
        return value

    try:
        cleaned = (
            str(value)
            .strip()
            .replace("%", "")
            .replace(",", "")
        )

        if cleaned in ("", "-", "N/A", "None"):
            return None

        return float(cleaned)

    except (ValueError, TypeError):
        return None


def to_int(value):

    number = to_number(value)

    return int(number) if number is not None else None


def date_string(value):

    if value is None:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return str(value)


def has_valid_player_id(player):

    player_id = getattr(player, "player_id", None)

    if player_id is None:
        return False

    return str(player_id).strip() not in ("", "0", "None")


def make_player_key(player, team, player_index):
    """
    Generate a stable player identifier.

    Valid API player IDs are preferred.

    Missing IDs, including 0, use a SHA256 fallback
    based on player and team identity.
    """

    if has_valid_player_id(player):

        return str(player.player_id)

    team_id = getattr(team, "team_id", None)

    team_short = getattr(team, "team_short", None)

    identity = (
        f"{player.name}|"
        f"{team_id}|"
        f"{team.team_name}|"
        f"{team_short}|"
        f"{player_index}"
    )

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:16]


# ============================================================
# EVENT STORAGE
# ============================================================

def save_event(connection, event, year):

    connection.execute(
        """
        INSERT INTO events (
            event_id,
            event_name,
            year,
            start_date,
            end_date,
            source
        )
        VALUES (?, ?, ?, ?, ?, ?)

        ON CONFLICT(event_id) DO UPDATE SET
            event_name = excluded.event_name,
            year = excluded.year,
            start_date = excluded.start_date,
            end_date = excluded.end_date
        """,
        (
            str(event.id),
            event.name,
            year,
            date_string(event.start_date),
            date_string(event.end_date),
            "vlrdevapi",
        ),
    )


# ============================================================
# MATCH STORAGE
# ============================================================

def save_match(
    connection,
    series,
    event_id,
    year,
    event_name,
):

    team1_id = str(series.team1.id)
    team2_id = str(series.team2.id)

    score1 = to_int(series.score1)
    score2 = to_int(series.score2)

    winner_id = None

    if score1 is not None and score2 is not None:

        if score1 > score2:
            winner_id = team1_id

        elif score2 > score1:
            winner_id = team2_id

    connection.execute(
        """
        INSERT INTO matches (
            match_id,
            match_date,
            year,
            event_id,
            event_name,
            stage_name,
            team1_id,
            team1_name,
            team2_id,
            team2_name,
            team1_series_score,
            team2_series_score,
            winner_team_id,
            source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(match_id) DO UPDATE SET
            match_date = excluded.match_date,
            year = excluded.year,
            event_id = excluded.event_id,
            event_name = excluded.event_name,
            stage_name = excluded.stage_name,
            team1_id = excluded.team1_id,
            team1_name = excluded.team1_name,
            team2_id = excluded.team2_id,
            team2_name = excluded.team2_name,
            team1_series_score = excluded.team1_series_score,
            team2_series_score = excluded.team2_series_score,
            winner_team_id = excluded.winner_team_id
        """,
        (
            str(series.series_id),
            date_string(series.datetime),
            year,
            str(event_id),
            event_name,
            series.stage,
            team1_id,
            series.team1.name,
            team2_id,
            series.team2.name,
            score1,
            score2,
            winner_id,
            "vlrdevapi",
        ),
    )


# ============================================================
# MAP STORAGE
# ============================================================

def save_map(connection, series, game):

    map_record_id = (
        f"{series.series_id}_{game.game_id}"
    )

    score1 = to_int(game.team1_score)
    score2 = to_int(game.team2_score)

    winner_id = None

    if score1 is not None and score2 is not None:

        if score1 > score2:
            winner_id = str(series.team1.id)

        elif score2 > score1:
            winner_id = str(series.team2.id)

    connection.execute(
        """
        INSERT INTO maps (
            map_record_id,
            match_id,
            map_number,
            map_name,
            team1_rounds,
            team2_rounds,
            winner_team_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(map_record_id) DO UPDATE SET
            map_number = excluded.map_number,
            map_name = excluded.map_name,
            team1_rounds = excluded.team1_rounds,
            team2_rounds = excluded.team2_rounds,
            winner_team_id = excluded.winner_team_id
        """,
        (
            map_record_id,
            str(series.series_id),
            game.order,
            game.map_name,
            score1,
            score2,
            winner_id,
        ),
    )

    return map_record_id


# ============================================================
# PLAYER STATISTICS STORAGE
# ============================================================

def save_player_stats(
    connection,
    series,
    game,
    map_record_id,
):
    """
    Fetch and save player statistics for one map.

    Old records for this map are replaced so that
    previously collided player IDs cannot remain.

    Returns the actual number of unique saved records.
    """

    result = vlrdevapi.series.players(
        series_id=series.series_id,
        game_id=game.game_id,
    )

    teams = [
        result.team1,
        result.team2,
    ]

    # Remove old records only after the API request succeeds.
    connection.execute(
        """
        DELETE FROM player_map_stats
        WHERE map_record_id = ?
        """,
        (map_record_id,),
    )

    for team in teams:

        for player_index, player in enumerate(team.players):

            stats = player.stats.overall

            player_key = make_player_key(
                player,
                team,
                player_index,
            )

            stat_id = (
                f"{map_record_id}_{player_key}"
            )

            agent = (
                ", ".join(player.agents)
                if player.agents
                else None
            )

            valid_player_id = (
                str(player.player_id)
                if has_valid_player_id(player)
                else None
            )

            connection.execute(
                """
                INSERT INTO player_map_stats (
                    stat_id,
                    match_id,
                    map_record_id,
                    player_id,
                    player_name,
                    team_name,
                    agent,
                    acs,
                    kills,
                    deaths,
                    assists,
                    adr,
                    kast,
                    headshot_pct
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(stat_id) DO UPDATE SET
                    player_id = excluded.player_id,
                    player_name = excluded.player_name,
                    team_name = excluded.team_name,
                    agent = excluded.agent,
                    acs = excluded.acs,
                    kills = excluded.kills,
                    deaths = excluded.deaths,
                    assists = excluded.assists,
                    adr = excluded.adr,
                    kast = excluded.kast,
                    headshot_pct = excluded.headshot_pct
                """,
                (
                    stat_id,
                    str(series.series_id),
                    map_record_id,
                    valid_player_id,
                    player.name,
                    team.team_name,
                    agent,
                    to_number(stats.acs),
                    to_int(stats.kills),
                    to_int(stats.deaths),
                    to_int(stats.assists),
                    to_number(stats.adr),
                    to_number(stats.kast),
                    to_number(stats.hs_percent),
                ),
            )

    # Count actual unique records in SQLite.
    actual_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM player_map_stats
        WHERE map_record_id = ?
        """,
        (map_record_id,),
    ).fetchone()[0]

    return actual_count


# ============================================================
# COLLECTION STATUS
# ============================================================

def update_collection_status(
    connection,
    map_record_id,
    match_id,
    event_id,
    status,
    player_count=0,
    error_message=None,
):

    connection.execute(
        """
        INSERT INTO collection_status (
            map_record_id,
            match_id,
            event_id,
            status,
            player_count,
            error_message,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(map_record_id) DO UPDATE SET
            status = excluded.status,
            player_count = excluded.player_count,
            error_message = excluded.error_message,
            updated_at = excluded.updated_at
        """,
        (
            map_record_id,
            str(match_id),
            str(event_id),
            status,
            player_count,
            error_message,
            datetime.now().isoformat(),
        ),
    )


def already_collected(connection, map_record_id):
    """
    A map is complete only if its status is success
    and exactly 10 player records are actually stored.
    """

    row = connection.execute(
        """
        SELECT
            cs.status,
            COUNT(ps.stat_id) AS actual_players
        FROM collection_status cs
        LEFT JOIN player_map_stats ps
            ON cs.map_record_id = ps.map_record_id
        WHERE cs.map_record_id = ?
        GROUP BY cs.map_record_id, cs.status
        """,
        (map_record_id,),
    ).fetchone()

    return (
        row is not None
        and row[0] == "success"
        and row[1] == EXPECTED_PLAYERS_PER_MAP
    )


# ============================================================
# PROCESS ONE MATCH
# ============================================================

def process_match(
    connection,
    match,
    event_id,
    year,
    event_name,
    counters,
):

    series_id = match.match_id

    try:

        series = vlrdevapi.series.info(
            series_id=series_id
        )

        save_match(
            connection,
            series,
            event_id,
            year,
            event_name,
        )

        connection.commit()

        print(
            f"\nMATCH: {series.team1.name} "
            f"vs {series.team2.name}"
        )

        for game in series.games:

            if not game.played:

                print(
                    f"  SKIPPED: {game.map_name} "
                    "(unplayed)"
                )

                counters["unplayed"] += 1

                continue

            map_record_id = (
                f"{series.series_id}_{game.game_id}"
            )

            if already_collected(
                connection,
                map_record_id,
            ):

                print(
                    f"  ALREADY COLLECTED: {game.map_name}"
                )

                counters["already_collected"] += 1

                continue

            try:

                map_record_id = save_map(
                    connection,
                    series,
                    game,
                )

                connection.commit()

                print(
                    f"  COLLECTING: {game.map_name}"
                )

                player_count = save_player_stats(
                    connection,
                    series,
                    game,
                    map_record_id,
                )

                if player_count == EXPECTED_PLAYERS_PER_MAP:

                    update_collection_status(
                        connection,
                        map_record_id,
                        series.series_id,
                        event_id,
                        "success",
                        player_count,
                    )

                    counters["maps"] += 1
                    counters["players"] += player_count

                    print(
                        f"    SUCCESS: {player_count} "
                        "unique player records saved."
                    )

                elif player_count == 0:

                    update_collection_status(
                        connection,
                        map_record_id,
                        series.series_id,
                        event_id,
                        "no_data",
                        0,
                        "API returned no player records.",
                    )

                    counters["no_data"] += 1

                    print("    NO PLAYER DATA")

                else:

                    update_collection_status(
                        connection,
                        map_record_id,
                        series.series_id,
                        event_id,
                        "failed",
                        player_count,
                        (
                            f"Expected {EXPECTED_PLAYERS_PER_MAP} "
                            f"players but saved {player_count}."
                        ),
                    )

                    counters["failed"] += 1

                    print(
                        f"    INCOMPLETE: {player_count}/"
                        f"{EXPECTED_PLAYERS_PER_MAP} "
                        "unique player records."
                    )

                connection.commit()

            except Exception as error:

                connection.rollback()

                try:

                    map_record_id = save_map(
                        connection,
                        series,
                        game,
                    )

                    update_collection_status(
                        connection,
                        map_record_id,
                        series.series_id,
                        event_id,
                        "failed",
                        0,
                        str(error)[:1000],
                    )

                    connection.commit()

                except Exception:

                    connection.rollback()

                counters["failed"] += 1

                print(
                    f"    ERROR: {error}"
                )

            time.sleep(REQUEST_DELAY)

    except Exception as error:

        connection.rollback()

        counters["match_errors"] += 1

        print(
            f"\nMATCH ERROR: {series_id}: {error}"
        )

    time.sleep(SERIES_DELAY)


# ============================================================
# PROCESS ONE EVENT
# ============================================================

def collect_event(year, event_id):

    print("\n" + "=" * 75)
    print(f"YEAR {year} | EVENT ID {event_id}")
    print("=" * 75)

    counters = {
        "matches": 0,
        "maps": 0,
        "players": 0,
        "unplayed": 0,
        "already_collected": 0,
        "no_data": 0,
        "failed": 0,
        "match_errors": 0,
    }

    connection = get_connection()

    try:

        event = vlrdevapi.event.info(
            event_id=event_id
        )

        print(f"EVENT: {event.name}")
        print(f"START: {event.start_date}")
        print(f"END: {event.end_date}")

        save_event(connection, event, year)

        connection.commit()

        matches_result = vlrdevapi.event.matches(
            event_id=event_id
        )

        matches = matches_result.matches

        if not matches:

            print("No matches found.")

            return counters

        print(f"TOTAL MATCHES: {len(matches)}")

        for index, match in enumerate(matches, start=1):

            print(
                f"\n[{index}/{len(matches)}] "
                f"Match ID: {match.match_id}"
            )

            process_match(
                connection,
                match,
                event_id,
                year,
                event.name,
                counters,
            )

            counters["matches"] += 1

    except Exception as error:

        connection.rollback()

        print(f"EVENT ERROR: {error}")

        traceback.print_exc()

    finally:

        connection.close()

    print("\nEVENT SUMMARY")

    for key, value in counters.items():

        print(f"{key}: {value}")

    return counters


# ============================================================
# RECOVER SPECIFIC INCOMPLETE MAPS
# ============================================================

def recover_incomplete_maps():

    print("\n" + "=" * 75)
    print("VALORANT PRO META TRACKER")
    print("TARGETED MAP RECOVERY")
    print("=" * 75)

    connection = get_connection()

    recovered = 0
    failed = 0

    try:

        for target in INCOMPLETE_MAPS:

            series_id = target["series_id"]
            game_id = target["game_id"]
            event_id = target["event_id"]

            map_record_id = (
                f"{series_id}_{game_id}"
            )

            print("\n" + "-" * 65)
            print(f"MAP ID: {map_record_id}")
            print("-" * 65)

            try:

                series = vlrdevapi.series.info(
                    series_id=series_id
                )

                game = next(
                    (
                        item
                        for item in series.games
                        if str(item.game_id) == str(game_id)
                    ),
                    None,
                )

                if game is None:

                    raise ValueError(
                        "The requested map was not found."
                    )

                if not game.played:

                    raise ValueError(
                        "The requested map was not played."
                    )

                # Save the refreshed map information.
                save_map(
                    connection,
                    series,
                    game,
                )

                connection.commit()

                # The player records are replaced inside
                # save_player_stats after the API responds.
                player_count = save_player_stats(
                    connection,
                    series,
                    game,
                    map_record_id,
                )

                if player_count == EXPECTED_PLAYERS_PER_MAP:

                    update_collection_status(
                        connection,
                        map_record_id,
                        series_id,
                        event_id,
                        "success",
                        player_count,
                    )

                    connection.commit()

                    recovered += 1

                    print(
                        f"RECOVERY SUCCESSFUL: "
                        f"{player_count}/"
                        f"{EXPECTED_PLAYERS_PER_MAP} players."
                    )

                else:

                    update_collection_status(
                        connection,
                        map_record_id,
                        series_id,
                        event_id,
                        "failed",
                        player_count,
                        (
                            f"Recovery returned {player_count} "
                            f"unique players; expected "
                            f"{EXPECTED_PLAYERS_PER_MAP}."
                        ),
                    )

                    connection.commit()

                    failed += 1

                    print(
                        f"RECOVERY INCOMPLETE: "
                        f"{player_count}/"
                        f"{EXPECTED_PLAYERS_PER_MAP} players."
                    )

            except Exception as error:

                connection.rollback()

                failed += 1

                print(f"RECOVERY FAILED: {error}")

            time.sleep(REQUEST_DELAY)

    finally:

        connection.close()

    print("\n" + "=" * 75)
    print("RECOVERY SUMMARY")
    print("=" * 75)

    print(f"Maps recovered: {recovered}")
    print(f"Maps failed:    {failed}")

    print("\nRecovery process finished.")


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "VALORANT international tournament collector"
        )
    )

    selection = parser.add_mutually_exclusive_group(
        required=True
    )

    selection.add_argument(
        "--event",
        type=int,
        help="Collect one event using its VLR event ID.",
    )

    selection.add_argument(
        "--all",
        action="store_true",
        help="Collect all 18 international tournaments.",
    )

    selection.add_argument(
        "--repair-incomplete",
        action="store_true",
        help="Recover the three previously identified incomplete maps.",
    )

    args = parser.parse_args()

    if args.repair_incomplete:

        recover_incomplete_maps()

        return

    selected_events = []

    for year, event_ids in EVENTS.items():

        for event_id in event_ids:

            if args.all or args.event == event_id:

                selected_events.append(
                    (year, event_id)
                )

    if args.event and not selected_events:

        parser.error(
            f"Event ID {args.event} is not in the tournament inventory."
        )

    total = {
        "events": 0,
        "matches": 0,
        "maps": 0,
        "players": 0,
        "unplayed": 0,
        "already_collected": 0,
        "no_data": 0,
        "failed": 0,
        "match_errors": 0,
    }

    print("=" * 75)
    print("VALORANT PRO META TRACKER")
    print("HISTORICAL DATA COLLECTION")
    print("=" * 75)

    for year, event_id in selected_events:

        result = collect_event(
            year,
            event_id,
        )

        total["events"] += 1

        for key in result:

            total[key] += result[key]

    print("\n" + "=" * 75)
    print("COLLECTION SESSION SUMMARY")
    print("=" * 75)

    for key, value in total.items():

        print(f"{key}: {value}")

    print("\nCollection session finished.")
    print("Your database contains the saved results.")


if __name__ == "__main__":

    main()
