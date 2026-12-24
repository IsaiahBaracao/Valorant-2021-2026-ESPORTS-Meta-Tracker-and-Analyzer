
"""Seed top-eight international VALORANT tournament placements."""

import re
import sqlite3

from src.database import DATABASE_PATH


PLACEMENTS = {
    # ======================== 2021 ========================

    "353": (2021, [
        ("Sentinels", 1), ("FNATIC", 2),
        ("NUTURN", 3), ("Team Liquid", 4),
        ("Team Vikings", 5), ("Version1", 5),
        ("KRÜ Esports", 7), ("X10 Esports", 7),
    ]),
    "466": (2021, [
        ("Gambit Esports", 1), ("ENVY", 2),
        ("100 Thieves", 3), ("G2 Esports", 3),
        ("Vision Strikers", 5), ("Sentinels", 5),
        ("Acend", 5), ("KRÜ Esports", 5),
    ]),
    "449": (2021, [
        ("Acend", 1), ("Gambit Esports", 2),
        ("KRÜ Esports", 3), ("Team Liquid", 3),
        ("FNATIC", 5), ("X10 Esports", 5),
        ("Cloud9", 5), ("Team Secret", 5),
    ]),

    # ======================== 2022 ========================

    "926": (2022, [
        ("OpTic Gaming", 1), ("LOUD", 2),
        ("ZETA DIVISION", 3), ("Paper Rex", 4),
        ("G2 Esports", 5), ("KIWOOM DRX", 5),
        ("The Guard", 7), ("Team Liquid", 7),
    ]),
    "1014": (2022, [
        ("FunPlus Phoenix", 1), ("Paper Rex", 2),
        ("OpTic Gaming", 3), ("FNATIC", 4),
        ("KIWOOM DRX", 5), ("LEVIATÁN", 5),
        ("Guild Esports", 7), ("XSET", 7),
    ]),
    "1015": (2022, [
        ("LOUD", 1), ("OpTic Gaming", 2),
        ("KIWOOM DRX", 3), ("FunPlus Phoenix", 4),
        ("XSET", 5), ("FNATIC", 5),
        ("LEVIATÁN", 7), ("Team Liquid", 7),
    ]),

    # ======================== 2023 ========================

    "1188": (2023, [
        ("FNATIC", 1), ("LOUD", 2),
        ("KIWOOM DRX", 3), ("Natus Vincere", 3),
        ("NRG", 5), ("TALON", 5),
        ("LEVIATÁN", 5), ("100 Thieves", 5),
    ]),
    "1494": (2023, [
        ("FNATIC", 1), ("Evil Geniuses", 2),
        ("Paper Rex", 3), ("NRG", 4),
        ("Team Liquid", 5), ("EDward Gaming", 5),
        ("KIWOOM DRX", 7), ("LOUD", 7),
    ]),
    "1657": (2023, [
        ("Evil Geniuses", 1), ("Paper Rex", 2),
        ("LOUD", 3), ("FNATIC", 4),
        ("KIWOOM DRX", 5), ("EDward Gaming", 5),
        ("Bilibili Gaming", 7), ("FUT Esports", 7),
    ]),

    # ======================== 2024 ========================

    "1921": (2024, [
        ("Sentinels", 1), ("Gen.G", 2),
        ("Paper Rex", 3), ("LOUD", 4),
        ("EDward Gaming", 5), ("Karmine Corp", 5),
        ("FunPlus Phoenix", 7), ("Team Heretics", 7),
    ]),
    "1999": (2024, [
        ("Gen.G", 1), ("Team Heretics", 2),
        ("G2 Esports", 3), ("100 Thieves", 4),
        ("Paper Rex", 5), ("FUT Esports", 5),
        ("EDward Gaming", 7), ("FNATIC", 7),
    ]),
    "2097": (2024, [
        ("EDward Gaming", 1), ("Team Heretics", 2),
        ("LEVIATÁN", 3), ("Sentinels", 4),
        ("KIWOOM DRX", 5), ("FNATIC", 5),
        ("Trace Esports", 7), ("G2 Esports", 7),
    ]),

    # ======================== 2025 ========================

    "2281": (2025, [
        ("T1", 1), ("G2 Esports", 2),
        ("EDward Gaming", 3), ("Team Vitality", 4),
        ("KIWOOM DRX", 5), ("Team Liquid", 5),
        ("Sentinels", 7), ("Trace Esports", 7),
    ]),
    "2282": (2025, [
        ("Paper Rex", 1), ("FNATIC", 2),
        ("Wolves Esports", 3), ("G2 Esports", 4),
        ("Gen.G", 5), ("Sentinels", 5),
        ("Xi Lai Gaming", 7), ("Rex Regum Qeon", 7),
    ]),
    "2283": (2025, [
        ("NRG", 1), ("FNATIC", 2),
        ("KIWOOM DRX", 3), ("Paper Rex", 4),
        ("MIBR", 5), ("Team Heretics", 5),
        ("G2 Esports", 7), ("GIANTX", 7),
    ]),

    # ======================== 2026 ========================

    "2760": (2026, [
        ("Nongshim RedForce", 1), ("Paper Rex", 2),
        ("NRG", 3), ("G2 Esports", 4),
        ("All Gamers", 5), ("BBL Esports", 5),
        ("Gentle Mates", 7), ("FURIA", 7),
    ]),
    "2765": (2026, [
        ("LEVIATÁN", 1), ("Paper Rex", 2),
        ("EDward Gaming", 3), ("Team Vitality", 4),
        ("FUT Esports", 5), ("Xi Lai Gaming", 5),
        ("G2 Esports", 7), ("Team Heretics", 7),
    ]),
    "2766": (2026, [
        ("LOUD", 1), ("Team Vitality", 2),
        ("100 Thieves", 3), ("G2 Esports", 4),
        ("NRG", 5), ("T1", 5),
        ("Nongshim RedForce", 7), ("Paper Rex", 7),
    ]),
}


VALID_PLACEMENTS = {1, 2, 3, 4, 5, 7}


def make_result_id(event_id, team_name):
    team_slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        team_name.lower()
    ).strip("_")

    return f"{event_id}_{team_slug}"


def main():
    connection = sqlite3.connect(DATABASE_PATH)

    inserted = 0
    updated = 0

    try:
        cursor = connection.cursor()

        for event_id, (year, teams) in PLACEMENTS.items():

            event = cursor.execute(
                """
                SELECT event_name, year
                FROM events
                WHERE event_id = ?
                """,
                (event_id,),
            ).fetchone()

            if event is None:
                raise ValueError(
                    f"Event {event_id} is missing from database."
                )

            event_name, database_year = event

            if database_year != year:
                raise ValueError(
                    f"Year mismatch for event {event_id}."
                )

            if len(teams) != 8:
                raise ValueError(
                    f"{event_name} must have exactly 8 entries."
                )

            if len({team for team, _ in teams}) != 8:
                raise ValueError(
                    f"Duplicate team found in {event_name}."
                )

            for team_name, placement in teams:

                if placement not in VALID_PLACEMENTS:
                    raise ValueError(
                        f"Invalid placement for {team_name}."
                    )

                team_exists = cursor.execute(
                    """
                    SELECT 1
                    FROM matches
                    WHERE event_id = ?
                    AND (
                        team1_name = ?
                        OR team2_name = ?
                    )
                    LIMIT 1
                    """,
                    (event_id, team_name, team_name),
                ).fetchone()

                if team_exists is None:
                    raise ValueError(
                        f"{team_name} not found in event {event_id}."
                    )

                result_id = make_result_id(
                    event_id,
                    team_name
                )

                existing = cursor.execute(
                    """
                    SELECT 1
                    FROM team_event_results
                    WHERE result_id = ?
                    """,
                    (result_id,),
                ).fetchone()

                cursor.execute(
                    """
                    INSERT INTO team_event_results (
                        result_id,
                        year,
                        event_name,
                        team_name,
                        final_placement,
                        qualification_scope,
                        source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)

                    ON CONFLICT(result_id) DO UPDATE SET
                        year = excluded.year,
                        event_name = excluded.event_name,
                        team_name = excluded.team_name,
                        final_placement = excluded.final_placement,
                        qualification_scope = excluded.qualification_scope,
                        source = excluded.source
                    """,
                    (
                        result_id,
                        year,
                        event_name,
                        team_name,
                        placement,
                        "international_top_8",
                        "VLR.gg tournament standings",
                    ),
                )

                if existing:
                    updated += 1
                else:
                    inserted += 1

        connection.commit()

        print("=" * 60)
        print("TEAM PLACEMENT IMPORT COMPLETE")
        print("=" * 60)

        print(f"New records:     {inserted}")
        print(f"Updated records: {updated}")

        print("\nPLACEMENT COUNTS BY YEAR:")

        rows = cursor.execute(
            """
            SELECT year, event_name, COUNT(*)
            FROM team_event_results
            GROUP BY year, event_name
            ORDER BY year, event_name
            """
        ).fetchall()

        for year, event_name, count in rows:
            print(f"{year} | {event_name}: {count} teams")

        total = cursor.execute(
            """
            SELECT COUNT(*)
            FROM team_event_results
            """
        ).fetchone()[0]

        print(f"\nTOTAL PLACEMENT RECORDS: {total}")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()
