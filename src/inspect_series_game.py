
import vlrdevapi
import json

# Use the first match from Masters Reykjavik 2021
MATCH_ID = 19071

print("=" * 75)
print("SERIES GAME OBJECT INSPECTION")
print("=" * 75)

series = vlrdevapi.series.info(series_id=MATCH_ID)

print("\nSERIES ATTRIBUTES:")
print(dir(series))

print("\nGAME OBJECTS:")

for index, game in enumerate(series.games, start=1):

    print(f"\nMAP {index}: {game.map_name}")
    print("-" * 75)

    # Show every available attribute
    print("Available attributes:")
    print(dir(game))

    # Show the actual stored data
    if hasattr(game, "model_dump"):
        print("\nComplete game data:")
        print(
            json.dumps(
                game.model_dump(),
                indent=4,
                default=str
            )
        )
    else:
        print("\nObject dictionary:")
        print(vars(game))

    print("\n" + "=" * 75)
