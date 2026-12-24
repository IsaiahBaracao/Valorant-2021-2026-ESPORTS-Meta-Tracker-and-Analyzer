
import vlrdevapi


EVENTS = {
    2021: 449,
    2022: 1015,
    2023: 1657
}


def inspect_matches():

    print("CHAMPIONS HISTORICAL MATCH INSPECTION")
    print("=" * 75)

    for year, event_id in EVENTS.items():

        print(f"\nCHAMPIONS {year}")
        print("-" * 75)

        try:
            results = vlrdevapi.event.matches(
                event_id=event_id
            )

            print(f"Total matches retrieved: {len(results.matches)}")

            for match in results.matches[:5]:

                team1 = match.teams[0]
                team2 = match.teams[1]

                print(
                    f"Match ID: {match.match_id} | "
                    f"{team1.name} vs {team2.name}"
                )

        except Exception as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    inspect_matches()

