
import vlrdevapi
import json

def inspect_match_stats():
    series_id = 670471

    print("INSPECTING MATCH STATISTICS")
    print("=" * 70)

    try:
        # Retrieve match information
        info = vlrdevapi.series.info(series_id=series_id)

        print("\n1. MATCH INFORMATION")
        print("=" * 70)
        print(f"Match: {info.team1.name} vs {info.team2.name}")
        print(f"Score: {info.score1} - {info.score2}")
        print(f"Event: {info.event_name}")

        # Retrieve player statistics across all maps
        print("\n2. PLAYER STATISTICS")
        print("=" * 70)

        players = vlrdevapi.series.players(
            series_id=series_id,
            game_id="all"
        )

        # Display the returned data structure
        if hasattr(players, "model_dump"):
            data = players.model_dump()
        else:
            data = players

        print(json.dumps(data, indent=2, default=str)[:12000])

        print("\n3. MAP INFORMATION")
        print("=" * 70)

        if hasattr(info, "games"):
            for game in info.games:
                print(game)

    except Exception as error:
        print("ERROR:", error)

if __name__ == "__main__":
    inspect_match_stats()
