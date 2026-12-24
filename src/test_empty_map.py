
import vlrdevapi

MATCH_ID = 247100
GAME_ID = 137397


def inspect_empty_map():

    print("INVESTIGATING EMPTY MAP STATISTICS")
    print("=" * 65)

    result = vlrdevapi.series.players(
        series_id=MATCH_ID,
        game_id=GAME_ID
    )

    print("\nRESULT TYPE:")
    print(type(result))

    print("\nRESULT ATTRIBUTES:")
    print(dir(result))

    print("\nTEAM 1:")
    print(result.team1)

    print("\nTEAM 2:")
    print(result.team2)

    print("\nMAP INFORMATION:")
    print("Series ID:", result.series_id)
    print("Game ID:", result.game_id)
    print("Map:", result.map_name)

    print("\nPLAYER COUNTS:")
    print("Team 1:", len(result.team1.players))
    print("Team 2:", len(result.team2.players))


if __name__ == "__main__":
    inspect_empty_map()
