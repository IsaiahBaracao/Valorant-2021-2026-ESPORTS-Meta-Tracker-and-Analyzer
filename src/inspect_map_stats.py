
import vlrdevapi
import json

def inspect_map_stats():
    series_id = 670471
    game_id = 267819

    print("INSPECTING MAP-SPECIFIC PLAYER STATISTICS")
    print("=" * 70)

    try:
        players = vlrdevapi.series.players(
            series_id=series_id,
            game_id=game_id
        )

        if hasattr(players, "model_dump"):
            data = players.model_dump()
        else:
            data = players

        print(json.dumps(data, indent=2, default=str))

    except Exception as error:
        print("ERROR:", error)

if __name__ == "__main__":
    inspect_map_stats()
