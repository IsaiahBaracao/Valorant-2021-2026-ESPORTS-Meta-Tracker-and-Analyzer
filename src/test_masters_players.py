
import vlrdevapi
import time
import traceback

EVENTS = {
    "2021 Masters Reykjavik": 353,
    "2023 LOCK//IN Sao Paulo": 1188,
    "2024 Masters Madrid": 1921,
    "2026 Masters London": 2765
}

print("=" * 75)
print("MASTERS AND LOCK//IN PLAYER STATISTICS TEST")
print("=" * 75)

for event_name, event_id in EVENTS.items():

    print(f"\nEVENT: {event_name}")
    print("-" * 75)

    matches = vlrdevapi.event.matches(event_id=event_id)

    if not matches.matches:
        print("No matches found.")
        continue

    match = matches.matches[0]

    print(f"Match ID: {match.match_id}")
    print(
        f"Match: {match.teams[0].name} "
        f"vs {match.teams[1].name}"
    )

    # Retrieve the series information separately.
    series = vlrdevapi.series.info(
        series_id=match.match_id
    )

    total_maps = 0
    total_players = 0
    skipped_maps = 0

    print("\nMAPS:")

    for game in series.games:

        print(f"\nMap: {game.map_name}")

        if not game.played:
            print("Not played. Skipping.")
            skipped_maps += 1
            continue

        try:
            result = vlrdevapi.series.players(
                series_id=match.match_id,
                game_id=game.game_id
            )

            team1 = result.team1
            team2 = result.team2

            players = team1.players + team2.players

            if not players:
                print("No player statistics available.")
                continue

            print(f"Team 1: {team1.team_name}")
            print(f"Team 2: {team2.team_name}")

            for team in [team1, team2]:

                print(f"\n{team.team_name}:")

                for player in team.players:

                    stats = player.stats.overall

                    agent = (
                        ", ".join(player.agents)
                        if player.agents else "Unknown"
                    )

                    print(
                        f"{player.name:15} "
                        f"Agent: {agent:12} "
                        f"ACS: {stats.acs} "
                        f"K/D: {stats.kills}/{stats.deaths} "
                        f"ADR: {stats.adr} "
                        f"KAST: {stats.kast}"
                    )

            total_maps += 1
            total_players += len(players)

            print(
                f"\nPlayer records retrieved: {len(players)}"
            )

        except Exception:
            print("Map retrieval error:")
            traceback.print_exc()

        time.sleep(1)

    print("\nEVENT TEST SUMMARY")
    print(f"Maps with player data: {total_maps}")
    print(f"Maps skipped (unplayed): {skipped_maps}")
    print(f"Total player records: {total_players}")

    time.sleep(2)

print("\n" + "=" * 75)
print("ALL EVENT TESTS COMPLETED")
print("=" * 75)
