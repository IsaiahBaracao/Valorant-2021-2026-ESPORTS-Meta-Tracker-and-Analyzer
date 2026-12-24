
import vlrdevapi

MATCH_ID = 19071
GAME_ID = 34248  # Haven, 2021 Masters Reykjavik

print("=" * 75)
print("INSPECTING PLAYERS STATS OBJECT")
print("=" * 75)

result = vlrdevapi.series.players(
    series_id=MATCH_ID,
    game_id=GAME_ID
)

print("\nOBJECT TYPE:")
print(type(result))

print("\nAVAILABLE ATTRIBUTES:")
print(dir(result))

print("\nOBJECT CONTENT:")
print(vars(result))

print("\nSTRING REPRESENTATION:")
print(result)
