
import sqlite3
from config import DATABASE_PATH

connection = sqlite3.connect(DATABASE_PATH)
connection.row_factory = sqlite3.Row

print("=" * 75)
print("VALORANT PRO META TRACKER - DATABASE VERIFICATION")
print("=" * 75)

# --------------------------------------------------
# 1. OVERALL DATABASE COUNTS
# --------------------------------------------------

print("\n1. OVERALL DATABASE COUNTS")

tables = [
    "events",
    "matches",
    "maps",
    "player_map_stats",
    "collection_status",
]

for table in tables:
    count = connection.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

    print(f"{table:25} {count:>10,}")


# --------------------------------------------------
# 2. COLLECTION STATUS
# --------------------------------------------------

print("\n2. COLLECTION STATUS")

rows = connection.execute("""
    SELECT
        status,
        COUNT(*) AS map_count,
        SUM(player_count) AS player_count
    FROM collection_status
    GROUP BY status
    ORDER BY status
""").fetchall()

for row in rows:
    print(
        f"{row['status']:15} "
        f"Maps: {row['map_count']:5,} "
        f"Players: {row['player_count'] or 0:7,}"
    )


# --------------------------------------------------
# 3. RESULTS PER EVENT
# --------------------------------------------------

print("\n3. RESULTS PER EVENT")
print("-" * 75)

rows = connection.execute("""
    SELECT
        e.year,
        e.event_name,
        COUNT(DISTINCT m.match_id) AS matches,
        COUNT(DISTINCT mp.map_record_id) AS maps,
        COUNT(DISTINCT ps.stat_id) AS players
    FROM events e
    LEFT JOIN matches m
        ON e.event_id = m.event_id
    LEFT JOIN maps mp
        ON m.match_id = mp.match_id
    LEFT JOIN player_map_stats ps
        ON mp.map_record_id = ps.map_record_id
    GROUP BY e.event_id, e.year, e.event_name
    ORDER BY e.year, e.start_date
""").fetchall()

for row in rows:
    print(f"\n{row['year']} - {row['event_name']}")
    print(f"  Matches: {row['matches']:,}")
    print(f"  Maps:    {row['maps']:,}")
    print(f"  Players: {row['players']:,}")


# --------------------------------------------------
# 4. MAP PLAYER-COUNT VALIDATION
# --------------------------------------------------

print("\n4. MAP PLAYER-COUNT VALIDATION")
print("-" * 75)

rows = connection.execute("""
    SELECT
        m.event_name,
        mp.match_id,
        mp.map_record_id,
        mp.map_name,
        COUNT(ps.stat_id) AS actual_players
    FROM maps mp
    JOIN matches m
        ON mp.match_id = m.match_id
    LEFT JOIN player_map_stats ps
        ON mp.map_record_id = ps.map_record_id
    GROUP BY
        mp.map_record_id,
        m.event_name,
        mp.match_id,
        mp.map_name
    HAVING COUNT(ps.stat_id) != 10
    ORDER BY m.year, m.event_name, mp.match_id
""").fetchall()

if rows:
    print(f"Found {len(rows)} maps with player counts other than 10:")

    for row in rows:
        print(
            f"  {row['event_name']} | "
            f"Match {row['match_id']} | "
            f"{row['map_name']} | "
            f"Players: {row['actual_players']}"
        )
else:
    print("All maps have exactly 10 player records.")


# --------------------------------------------------
# 5. COLLECTION STATUS VS SAVED RECORDS
# --------------------------------------------------

print("\n5. COLLECTION STATUS VS SAVED RECORDS")
print("-" * 75)

rows = connection.execute("""
    SELECT
        cs.map_record_id,
        cs.status,
        cs.player_count AS reported_players,
        COUNT(ps.stat_id) AS actual_players
    FROM collection_status cs
    LEFT JOIN player_map_stats ps
        ON cs.map_record_id = ps.map_record_id
    GROUP BY
        cs.map_record_id,
        cs.status,
        cs.player_count
    HAVING cs.player_count != COUNT(ps.stat_id)
    ORDER BY cs.map_record_id
""").fetchall()

if rows:
    print(f"Found {len(rows)} discrepancies:")

    for row in rows:
        print(
            f"  Map ID: {row['map_record_id']} | "
            f"Status: {row['status']} | "
            f"Reported: {row['reported_players']} | "
            f"Actual: {row['actual_players']}"
        )
else:
    print("Collection status matches saved player records.")


# --------------------------------------------------
# 6. ORPHANED PLAYER RECORDS
# --------------------------------------------------

print("\n6. ORPHANED PLAYER RECORDS")
print("-" * 75)

orphaned = connection.execute("""
    SELECT COUNT(*)
    FROM player_map_stats ps
    LEFT JOIN maps mp
        ON ps.map_record_id = mp.map_record_id
    WHERE mp.map_record_id IS NULL
""").fetchone()[0]

print(f"Player records without a matching map: {orphaned}")


# --------------------------------------------------
# 7. FINAL SUMMARY
# --------------------------------------------------

print("\n7. FINAL SUMMARY")
print("=" * 75)

total_maps = connection.execute(
    "SELECT COUNT(*) FROM maps"
).fetchone()[0]

total_players = connection.execute(
    "SELECT COUNT(*) FROM player_map_stats"
).fetchone()[0]

total_status_players = connection.execute(
    "SELECT COALESCE(SUM(player_count), 0) FROM collection_status"
).fetchone()[0]

print(f"Total maps:                 {total_maps:,}")
print(f"Actual player records:      {total_players:,}")
print(f"Reported player records:    {total_status_players:,}")
print(f"Difference:                 {total_status_players - total_players:,}")
print(f"Maps with incorrect counts: {len(connection.execute('''
    SELECT mp.map_record_id
    FROM maps mp
    LEFT JOIN player_map_stats ps
        ON mp.map_record_id = ps.map_record_id
    GROUP BY mp.map_record_id
    HAVING COUNT(ps.stat_id) != 10
''').fetchall()):,}")

print("\nVERIFICATION COMPLETE")

connection.close()
