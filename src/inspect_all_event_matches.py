
import vlrdevapi
import time

EVENTS = {
    2021: {
        "Masters Reykjavik": 353,
        "Masters Berlin": 466,
        "Champions": 449
    },
    2022: {
        "Masters Reykjavik": 926,
        "Masters Copenhagen": 1014,
        "Champions": 1015
    },
    2023: {
        "LOCK//IN Sao Paulo": 1188,
        "Masters Tokyo": 1494,
        "Champions": 1657
    },
    2024: {
        "Masters Madrid": 1921,
        "Masters Shanghai": 1999,
        "Champions": 2097
    },
    2025: {
        "Masters Bangkok": 2281,
        "Masters Toronto": 2282,
        "Champions": 2283
    },
    2026: {
        "Masters Santiago": 2760,
        "Masters London": 2765,
        "Champions": 2766
    }
}


def inspect_all_events():

    print("=" * 85)
    print("INTERNATIONAL EVENT MATCH COVERAGE")
    print("=" * 85)

    total_events = 0
    total_matches = 0
    failed_events = []

    for year, events in EVENTS.items():

        print(f"\nYEAR: {year}")
        print("-" * 85)

        for event_name, event_id in events.items():

            total_events += 1

            try:
                result = vlrdevapi.event.matches(
                    event_id=event_id
                )

                matches = result.matches
                match_count = len(matches)

                total_matches += match_count

                print(f"\n{event_name} | ID: {event_id}")
                print(f"Completed/retrieved matches: {match_count}")

                for match in matches[:3]:

                    if len(match.teams) >= 2:

                        team1 = match.teams[0]
                        team2 = match.teams[1]

                        print(
                            f"  {team1.name} "
                            f"{team1.score} - "
                            f"{team2.score} "
                            f"{team2.name}"
                        )

                if match_count == 0:
                    failed_events.append(
                        (event_name, event_id, "No matches returned")
                    )

            except Exception as error:

                failed_events.append(
                    (event_name, event_id, str(error))
                )

                print(f"\n{event_name} | FAILED")
                print(error)

            # Keep requests reasonably spaced.
            time.sleep(1)

    print("\n" + "=" * 85)
    print("FINAL VALIDATION")
    print("=" * 85)

    print(f"Events checked: {total_events}")
    print(f"Total matches retrieved: {total_matches}")
    print(f"Events with problems: {len(failed_events)}")

    for event in failed_events:
        print(event)


if __name__ == "__main__":
    inspect_all_events()
