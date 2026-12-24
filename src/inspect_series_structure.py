
import vlrdevapi

EVENT_ID = 353

print("=" * 65)
print("EVENT STRUCTURE")
print("=" * 65)

event = vlrdevapi.event.info(event_id=EVENT_ID)

for key, value in vars(event).items():
    print(f"{key}: {value}")

print("\n" + "=" * 65)
print("SERIES STRUCTURE")
print("=" * 65)

matches = vlrdevapi.event.matches(event_id=EVENT_ID)

if matches.matches:
    match = matches.matches[0]

    series = vlrdevapi.series.info(
        series_id=match.match_id
    )

    for key, value in vars(series).items():
        print(f"{key}: {value}")

    print("\n" + "=" * 65)
    print("FIRST MAP STRUCTURE")
    print("=" * 65)

    if series.games:
        game = series.games[0]

        for key, value in vars(game).items():
            print(f"{key}: {value}")

