
"""
VALORANT PRO META TRACKER
DATABASE DATA PROFILING

Purpose:
1. Check table completeness.
2. Analyze event and year distribution.
3. Analyze match and map distribution.
4. Check player statistics completeness.
5. Analyze agent usage.
6. Analyze player performance statistics.
7. Detect duplicate and invalid records.
8. Check database relationships.

Run:
    python -m src.data_profile
"""

import sqlite3
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = (
    BASE_DIR
    / "data"
    / "database"
    / "valorant_meta.db"
)

LINE = "=" * 75
SEPARATOR = "-" * 75


# ============================================================
# DATABASE CONNECTION
# ============================================================

def connect_database():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found:\n{DB_PATH}"
        )

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    return conn


# ============================================================
# GENERAL HELPERS
# ============================================================

def print_header(title):
    print("\n" + LINE)
    print(title)
    print(LINE)


def print_section(title):
    print("\n" + SEPARATOR)
    print(title)
    print(SEPARATOR)


def format_number(value):
    if value is None:
        return "N/A"

    return f"{value:,}"


def table_exists(conn, table_name):
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name = ?
    """, (table_name,))

    return cursor.fetchone() is not None


def get_count(conn, table_name):
    cursor = conn.cursor()

    cursor.execute(
        f"SELECT COUNT(*) FROM {table_name}"
    )

    return cursor.fetchone()[0]


# ============================================================
# 0. TABLE COMPLETENESS
# ============================================================

def profile_table_completeness(conn):

    print_header("0. TABLE COMPLETENESS")

    tables = {
        "events": [
            "event_id",
            "event_name",
            "year",
            "start_date",
            "end_date",
            "source"
        ],

        "matches": [
            "match_id",
            "match_date",
            "year",
            "event_id",
            "event_name",
            "stage_name",
            "team1_id",
            "team1_name",
            "team2_id",
            "team2_name",
            "team1_series_score",
            "team2_series_score",
            "winner_team_id",
            "source"
        ],

        "maps": [
            "map_record_id",
            "match_id",
            "map_number",
            "map_name",
            "team1_rounds",
            "team2_rounds",
            "winner_team_id"
        ],

        "player_map_stats": [
            "stat_id",
            "match_id",
            "map_record_id",
            "player_id",
            "player_name",
            "team_name",
            "agent",
            "acs",
            "kills",
            "deaths",
            "assists",
            "adr",
            "kast",
            "headshot_pct"
        ],

        "team_event_results": [
            "result_id",
            "year",
            "event_name",
            "team_name",
            "final_placement",
            "qualification_scope",
            "source"
        ],

        "collection_status": [
            "map_record_id",
            "match_id",
            "event_id",
            "status",
            "player_count",
            "error_message",
            "updated_at"
        ]
    }

    cursor = conn.cursor()

    for table, columns in tables.items():

        if not table_exists(conn, table):
            print(f"\nTABLE: {table}")
            print("ERROR: Table does not exist.")
            continue

        print(f"\nTABLE: {table}")
        print(
            f"Rows: {get_count(conn, table):,}"
        )
        print(SEPARATOR)

        for column in columns:

            cursor.execute(f"""
                SELECT
                    SUM(
                        CASE
                            WHEN {column} IS NULL
                            THEN 1 ELSE 0
                        END
                    ),
                    SUM(
                        CASE
                            WHEN typeof({column}) = 'text'
                             AND TRIM({column}) = ''
                            THEN 1 ELSE 0
                        END
                    )
                FROM {table}
            """)

            result = cursor.fetchone()

            null_count = result[0] or 0
            empty_count = result[1] or 0

            print(
                f"{column:<25}"
                f"NULL: {null_count:>7,} | "
                f"EMPTY: {empty_count:>7,}"
            )


# ============================================================
# 1. EVENT AND YEAR DISTRIBUTION
# ============================================================

def profile_events(conn):

    print_header("1. EVENT AND YEAR DISTRIBUTION")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            e.year,
            e.event_name,
            e.start_date,
            e.end_date,
            COUNT(DISTINCT m.match_id) AS total_matches,
            COUNT(DISTINCT mp.map_record_id) AS total_maps,
            COUNT(DISTINCT p.stat_id) AS total_players
        FROM events AS e

        LEFT JOIN matches AS m
            ON e.event_id = m.event_id

        LEFT JOIN maps AS mp
            ON m.match_id = mp.match_id

        LEFT JOIN player_map_stats AS p
            ON mp.map_record_id = p.map_record_id

        GROUP BY
            e.event_id,
            e.year,
            e.event_name,
            e.start_date,
            e.end_date

        ORDER BY
            e.year,
            e.start_date,
            e.event_name
    """)

    rows = cursor.fetchall()

    current_year = None

    for row in rows:

        if row["year"] != current_year:

            current_year = row["year"]

            print(f"\nYEAR: {current_year}")
            print(SEPARATOR)

        print(f"Event:   {row['event_name']}")
        print(
            f"Dates:   {row['start_date']} "
            f"to {row['end_date']}"
        )
        print(
            f"Matches: {row['total_matches']:,}"
        )
        print(
            f"Maps:    {row['total_maps']:,}"
        )
        print(
            f"Players: {row['total_players']:,}"
        )
        print()


    print_section("YEAR TOTALS")

    cursor.execute("""
        SELECT
            e.year,
            COUNT(DISTINCT e.event_id) AS events,
            COUNT(DISTINCT m.match_id) AS matches,
            COUNT(DISTINCT mp.map_record_id) AS maps,
            COUNT(DISTINCT p.stat_id) AS players

        FROM events AS e

        LEFT JOIN matches AS m
            ON e.event_id = m.event_id

        LEFT JOIN maps AS mp
            ON m.match_id = mp.match_id

        LEFT JOIN player_map_stats AS p
            ON mp.map_record_id = p.map_record_id

        GROUP BY e.year
        ORDER BY e.year
    """)

    for row in cursor.fetchall():

        print(
            f"{row['year']} | "
            f"Events: {row['events']:2} | "
            f"Matches: {row['matches']:3} | "
            f"Maps: {row['maps']:3} | "
            f"Players: {row['players']:5,}"
        )


# ============================================================
# 2. MATCH DISTRIBUTION
# ============================================================

def profile_matches(conn):

    print_header("2. MATCH DISTRIBUTION")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            year,
            COUNT(*) AS total_matches
        FROM matches
        GROUP BY year
        ORDER BY year
    """)

    print("\nMATCHES PER YEAR")
    print(SEPARATOR)

    for row in cursor.fetchall():

        print(
            f"{row['year']}: "
            f"{row['total_matches']:,} matches"
        )


    cursor.execute("""
        SELECT
            event_name,
            COUNT(*) AS total_matches
        FROM matches
        GROUP BY event_id, event_name
        ORDER BY total_matches DESC
    """)

    print_section("MATCHES PER EVENT")

    for row in cursor.fetchall():

        print(
            f"{row['event_name']}: "
            f"{row['total_matches']:,}"
        )


    cursor.execute("""
        SELECT
            COUNT(*) AS total,
            SUM(
                CASE
                    WHEN team1_series_score =
                         team2_series_score
                    THEN 1 ELSE 0
                END
            ) AS tied_scores
        FROM matches
    """)

    row = cursor.fetchone()

    print_section("MATCH SCORE CHECKS")

    print(f"Total matches: {row['total']:,}")
    print(
        f"Matches with tied series scores: "
        f"{row['tied_scores'] or 0:,}"
    )


# ============================================================
# 3. MAP DISTRIBUTION
# ============================================================

def profile_maps(conn):

    print_header("3. MAP DISTRIBUTION")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            map_name,
            COUNT(*) AS total_maps
        FROM maps
        GROUP BY map_name
        ORDER BY total_maps DESC, map_name
    """)

    print("\nMAP PLAY FREQUENCY")
    print(SEPARATOR)

    for row in cursor.fetchall():

        print(
            f"{row['map_name']:<20}"
            f"{row['total_maps']:>8,}"
        )


    cursor.execute("""
        SELECT
            m.year,
            COUNT(mp.map_record_id) AS total_maps
        FROM matches AS m

        JOIN maps AS mp
            ON m.match_id = mp.match_id

        GROUP BY m.year
        ORDER BY m.year
    """)

    print_section("MAPS PER YEAR")

    for row in cursor.fetchall():

        print(
            f"{row['year']}: "
            f"{row['total_maps']:,} maps"
        )


    cursor.execute("""
        SELECT
            MIN(map_number) AS minimum_map_number,
            MAX(map_number) AS maximum_map_number,
            AVG(map_number) AS average_map_number
        FROM maps
    """)

    row = cursor.fetchone()

    print_section("MAP ORDER CHECK")

    print(
        f"Minimum map number: "
        f"{row['minimum_map_number']}"
    )
    print(
        f"Maximum map number: "
        f"{row['maximum_map_number']}"
    )
    print(
        f"Average map number: "
        f"{row['average_map_number']:.2f}"
    )


# ============================================================
# 4. PLAYER STATISTICS COMPLETENESS
# ============================================================

def profile_player_completeness(conn):

    print_header("4. PLAYER STATISTICS COMPLETENESS")

    columns = [
        "player_id",
        "player_name",
        "team_name",
        "agent",
        "acs",
        "kills",
        "deaths",
        "assists",
        "adr",
        "kast",
        "headshot_pct"
    ]

    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM player_map_stats
    """)

    total = cursor.fetchone()[0]

    print(f"Total player records: {total:,}")
    print()

    print(
        f"{'COLUMN':<20}"
        f"{'MISSING':>12}"
        f"{'COMPLETE':>12}"
        f"{'MISSING %':>13}"
    )

    print(SEPARATOR)

    for column in columns:

        cursor.execute(f"""
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE {column} IS NULL
        """)

        missing = cursor.fetchone()[0]

        complete = total - missing

        percentage = (
            missing / total * 100
            if total else 0
        )

        print(
            f"{column:<20}"
            f"{missing:>12,}"
            f"{complete:>12,}"
            f"{percentage:>12.2f}%"
        )


# ============================================================
# 5. AGENT USAGE
# ============================================================

def profile_agents(conn):

    print_header("5. AGENT USAGE")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            agent,
            COUNT(*) AS total_picks
        FROM player_map_stats
        WHERE agent IS NOT NULL
          AND TRIM(agent) != ''
        GROUP BY agent
        ORDER BY total_picks DESC, agent
    """)

    rows = cursor.fetchall()

    total = sum(row["total_picks"] for row in rows)

    print(f"\nTotal agent selections: {total:,}")
    print(SEPARATOR)

    print(
        f"{'AGENT':<25}"
        f"{'PICKS':>12}"
        f"{'PICK RATE':>15}"
    )

    print(SEPARATOR)

    for row in rows:

        percentage = (
            row["total_picks"] / total * 100
            if total else 0
        )

        print(
            f"{row['agent']:<25}"
            f"{row['total_picks']:>12,}"
            f"{percentage:>14.2f}%"
        )


    cursor.execute("""
        SELECT COUNT(*)
        FROM player_map_stats
        WHERE agent IS NULL
           OR TRIM(agent) = ''
    """)

    missing = cursor.fetchone()[0]

    print(SEPARATOR)
    print(f"Missing agent selections: {missing:,}")


# ============================================================
# 6. PLAYER PERFORMANCE STATISTICS
# ============================================================

def profile_player_statistics(conn):

    print_header("6. PLAYER PERFORMANCE STATISTICS")

    statistics = [
        "acs",
        "kills",
        "deaths",
        "assists",
        "adr",
        "kast",
        "headshot_pct"
    ]

    cursor = conn.cursor()

    for column in statistics:

        cursor.execute(f"""
            SELECT
                COUNT({column}) AS valid_count,
                MIN({column}) AS minimum,
                MAX({column}) AS maximum,
                AVG({column}) AS average
            FROM player_map_stats
        """)

        row = cursor.fetchone()

        print(f"\nSTATISTIC: {column.upper()}")
        print(f"Valid records: {row['valid_count']:,}")

        if row["valid_count"] == 0:

            print("No available values.")
            continue

        print(f"Minimum: {row['minimum']:.2f}")
        print(f"Maximum: {row['maximum']:.2f}")
        print(f"Average: {row['average']:.2f}")


# ============================================================
# 7. AGENT USAGE BY YEAR
# ============================================================

def profile_agent_years(conn):

    print_header("7. AGENT USAGE BY YEAR")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            m.year,
            p.agent,
            COUNT(*) AS total_picks

        FROM player_map_stats AS p

        JOIN matches AS m
            ON p.match_id = m.match_id

        WHERE p.agent IS NOT NULL
          AND TRIM(p.agent) != ''

        GROUP BY
            m.year,
            p.agent

        ORDER BY
            m.year,
            total_picks DESC,
            p.agent
    """)

    current_year = None

    for row in cursor.fetchall():

        if row["year"] != current_year:

            current_year = row["year"]

            print(f"\nYEAR: {current_year}")
            print(SEPARATOR)

        print(
            f"{row['agent']:<25}"
            f"{row['total_picks']:>8,} picks"
        )


# ============================================================
# 8. DUPLICATE RECORD CHECKS
# ============================================================

def profile_duplicates(conn):

    print_header("8. DUPLICATE RECORD CHECKS")

    cursor = conn.cursor()

    checks = {
        "Duplicate event IDs": """
            SELECT event_id, COUNT(*)
            FROM events
            GROUP BY event_id
            HAVING COUNT(*) > 1
        """,

        "Duplicate match IDs": """
            SELECT match_id, COUNT(*)
            FROM matches
            GROUP BY match_id
            HAVING COUNT(*) > 1
        """,

        "Duplicate map IDs": """
            SELECT map_record_id, COUNT(*)
            FROM maps
            GROUP BY map_record_id
            HAVING COUNT(*) > 1
        """,

        "Duplicate player stat IDs": """
            SELECT stat_id, COUNT(*)
            FROM player_map_stats
            GROUP BY stat_id
            HAVING COUNT(*) > 1
        """,

        "Duplicate player-map entries": """
            SELECT map_record_id, player_name, team_name, COUNT(*)
            FROM player_map_stats
            GROUP BY map_record_id, player_name, team_name
            HAVING COUNT(*) > 1
        """
    }

    for description, query in checks.items():

        cursor.execute(query)

        results = cursor.fetchall()

        print(f"\n{description}: {len(results)}")

        for row in results[:10]:

            print(f"  {tuple(row)}")


# ============================================================
# 9. INVALID VALUE CHECKS
# ============================================================

def profile_invalid_values(conn):

    print_header("9. INVALID VALUE CHECKS")

    checks = {
        "Negative ACS": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE acs < 0
        """,

        "Negative ADR": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE adr < 0
        """,

        "Negative kills": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE kills < 0
        """,

        "Negative deaths": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE deaths < 0
        """,

        "Negative assists": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE assists < 0
        """,

        "KAST outside 0-100": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE kast < 0 OR kast > 100
        """,

        "Headshot percentage outside 0-100": """
            SELECT COUNT(*)
            FROM player_map_stats
            WHERE headshot_pct < 0
               OR headshot_pct > 100
        """,

        "Maps with negative rounds": """
            SELECT COUNT(*)
            FROM maps
            WHERE team1_rounds < 0
               OR team2_rounds < 0
        """
    }

    cursor = conn.cursor()

    for description, query in checks.items():

        cursor.execute(query)

        count = cursor.fetchone()[0]

        print(
            f"{description:<45}"
            f"{count:>10,}"
        )


# ============================================================
# 10. DATABASE RELATIONSHIP CHECKS
# ============================================================

def profile_relationships(conn):

    print_header("10. DATABASE RELATIONSHIP CHECKS")

    cursor = conn.cursor()

    checks = {
        "Matches without events": """
            SELECT COUNT(*)
            FROM matches AS m
            LEFT JOIN events AS e
                ON m.event_id = e.event_id
            WHERE e.event_id IS NULL
        """,

        "Maps without matches": """
            SELECT COUNT(*)
            FROM maps AS mp
            LEFT JOIN matches AS m
                ON mp.match_id = m.match_id
            WHERE m.match_id IS NULL
        """,

        "Player records without matches": """
            SELECT COUNT(*)
            FROM player_map_stats AS p
            LEFT JOIN matches AS m
                ON p.match_id = m.match_id
            WHERE m.match_id IS NULL
        """,

        "Player records without maps": """
            SELECT COUNT(*)
            FROM player_map_stats AS p
            LEFT JOIN maps AS mp
                ON p.map_record_id = mp.map_record_id
            WHERE mp.map_record_id IS NULL
        """,

        "Collection statuses without maps": """
            SELECT COUNT(*)
            FROM collection_status AS cs
            LEFT JOIN maps AS mp
                ON cs.map_record_id = mp.map_record_id
            WHERE mp.map_record_id IS NULL
        """
    }

    for description, query in checks.items():

        cursor.execute(query)

        count = cursor.fetchone()[0]

        print(
            f"{description:<45}"
            f"{count:>10,}"
        )


    print_section("SQLITE FOREIGN KEY CHECK")

    cursor.execute("PRAGMA foreign_key_check")

    violations = cursor.fetchall()

    print(
        f"Foreign key violations: "
        f"{len(violations):,}"
    )

    for violation in violations[:10]:

        print(f"  {tuple(violation)}")


# ============================================================
# 11. COLLECTION STATUS
# ============================================================

def profile_collection_status(conn):

    print_header("11. COLLECTION STATUS")

    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            status,
            COUNT(*) AS total_maps,
            SUM(player_count) AS reported_players
        FROM collection_status
        GROUP BY status
        ORDER BY status
    """)

    print("\nSTATUS DISTRIBUTION")
    print(SEPARATOR)

    for row in cursor.fetchall():

        print(
            f"{row['status']:<20}"
            f"Maps: {row['total_maps']:>8,} | "
            f"Players: "
            f"{(row['reported_players'] or 0):>10,}"
        )


    cursor.execute("""
        SELECT
            COUNT(*) AS total_maps,
            SUM(player_count) AS reported_players
        FROM collection_status
    """)

    status_totals = cursor.fetchone()


    cursor.execute("""
        SELECT COUNT(*)
        FROM player_map_stats
    """)

    actual_players = cursor.fetchone()[0]


    print_section("REPORTED VS ACTUAL RECORDS")

    print(
        f"Maps in collection status: "
        f"{status_totals['total_maps']:,}"
    )

    print(
        f"Reported player records: "
        f"{(status_totals['reported_players'] or 0):,}"
    )

    print(
        f"Actual player records: "
        f"{actual_players:,}"
    )

    difference = (
        (status_totals["reported_players"] or 0)
        - actual_players
    )

    print(f"Difference: {difference:,}")


# ============================================================
# 12. FINAL SUMMARY
# ============================================================

def final_summary(conn):

    print_header("12. FINAL DATABASE SUMMARY")

    tables = [
        "events",
        "matches",
        "maps",
        "player_map_stats",
        "collection_status"
    ]

    for table in tables:

        print(
            f"{table:<25}"
            f"{get_count(conn, table):>12,}"
        )


    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM maps AS mp
        LEFT JOIN player_map_stats AS p
            ON mp.map_record_id = p.map_record_id
        GROUP BY mp.map_record_id
        HAVING COUNT(p.stat_id) != 10
    """)

    incorrect_maps = cursor.fetchall()

    cursor.execute("""
        SELECT COUNT(*)
        FROM player_map_stats AS p
        LEFT JOIN maps AS mp
            ON p.map_record_id = mp.map_record_id
        WHERE mp.map_record_id IS NULL
    """)

    orphaned_players = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM player_map_stats
    """)

    total_players = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM maps
    """)

    total_maps = cursor.fetchone()[0]

    expected_players = total_maps * 10

    print_section("FINAL VALIDATION")

    print(f"Total maps:                 {total_maps:,}")
    print(f"Expected player records:    {expected_players:,}")
    print(f"Actual player records:      {total_players:,}")
    print(f"Difference:                 {expected_players - total_players:,}")
    print(f"Maps with incorrect counts: {len(incorrect_maps):,}")
    print(f"Orphaned player records:    {orphaned_players:,}")

    if (
        total_players == expected_players
        and len(incorrect_maps) == 0
        and orphaned_players == 0
    ):

        print("\nDATABASE STRUCTURAL VALIDATION: PASSED")

    else:

        print("\nDATABASE STRUCTURAL VALIDATION: REVIEW REQUIRED")


# ============================================================
# MAIN PROGRAM
# ============================================================

def main():

    print_header(
        "VALORANT PRO META TRACKER - DATA PROFILING"
    )

    print(f"Database: {DB_PATH}")

    conn = connect_database()

    try:

        profile_table_completeness(conn)

        profile_events(conn)

        profile_matches(conn)

        profile_maps(conn)

        profile_player_completeness(conn)

        profile_agents(conn)

        profile_player_statistics(conn)

        profile_agent_years(conn)

        profile_duplicates(conn)

        profile_invalid_values(conn)

        profile_relationships(conn)

        profile_collection_status(conn)

        final_summary(conn)

    finally:

        conn.close()

    print_header("DATA PROFILING COMPLETE")


if __name__ == "__main__":
    main()
