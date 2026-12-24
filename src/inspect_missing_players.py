
import sqlite3
from config import DATABASE_PATH

MAPS = [
    "321373_164449",
    "359463_174782",
    "450589_203837",
]

connection = sqlite3.connect(DATABASE_PATH)
connection.row_factory = sqlite3.Row

for map_id in MAPS:
    print("\n" + "=" * 70)
    print(f"MAP: {map_id}")
    print("=" * 70)

    rows = connection.execute("""
        SELECT
            stat_id,
            player_id,
            player_name,
            team_name,
            agent
        FROM player_map_stats
        WHERE map_record_id = ?
        ORDER BY team_name, player_name
    """, (map_id,)).fetchall()

    print(f"Saved records: {len(rows)}")

    for row in rows:
        print(
            f"Player: {row['player_name']} | "
            f"Team: {row['team_name']} | "
            f"Player ID: {row['player_id']} | "
            f"Agent: {row['agent']} | "
            f"Stat ID: {row['stat_id']}"
        )

    missing_ids = sum(1 for row in rows if row["player_id"] is None)
    print(f"Records without API player IDs: {missing_ids}")

connection.close()

