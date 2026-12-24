
import vlrdevapi


def test_historical_matches():
    event_ids = [449, 1015, 1657]

    print("INSPECTING HISTORICAL TOURNAMENT DATA")
    print("=" * 75)

    for event_id in event_ids:
        try:
            event = vlrdevapi.event.info(event_id=event_id)
            results = vlrdevapi.event.matches(event_id=event_id)

            print(f"\nTournament: {event.name}")
            print(f"Event ID: {event.id}")
            print(f"Matches retrieved: {len(results.matches)}")

            print("\nResult object type:")
            print(type(results))

            print("\nAvailable pagination-related attributes:")
            attributes = [
                attr for attr in dir(results)
                if not attr.startswith("_")
                and any(word in attr.lower() for word in
                        ["page", "next", "total", "count", "match"])
            ]

            for attr in attributes:
                try:
                    value = getattr(results, attr)
                    if not callable(value):
                        print(f"{attr}: {value}")
                except Exception:
                    pass

            print("\nSample matches:")
            for match in results.matches[:3]:
                print(
                    f"{match.team1.name} "
                    f"{match.team1.score} - "
                    f"{match.team2.score} "
                    f"{match.team2.name}"
                )

            print("-" * 75)

        except Exception as error:
            print(f"Event {event_id} failed: {error}")


if __name__ == "__main__":
    test_historical_matches()
