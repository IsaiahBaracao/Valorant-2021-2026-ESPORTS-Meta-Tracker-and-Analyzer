
import vlrdevapi


def inspect_event_matches():
    event_id = 2765

    print("RETRIEVING COMPLETED TOURNAMENT MATCHES")
    print("=" * 75)

    try:
        # Get tournament information
        event = vlrdevapi.event(event_id)
        info = event.info()

        print(f"Tournament: {info.name}")
        print(f"Start date: {info.start_date}")
        print(f"End date: {info.end_date}")

        # Retrieve completed matches
        result = event.matches(state="completed")
        matches = result.matches or []

        print(f"\nCompleted matches retrieved: {len(matches)}")
        print("=" * 75)

        for match in matches:
            print(f"\nMatch ID: {match.match_id}")
            print(f"Stage: {match.stage or 'Unknown'}")
            print(f"Phase: {match.phase or 'Unknown'}")
            print(f"Date: {match.match_date or 'Unknown'}")

            if match.teams and len(match.teams) >= 2:
                team1 = match.teams[0]
                team2 = match.teams[1]

                print(
                    f"Match: {team1.name} "
                    f"{team1.score} - {team2.score} "
                    f"{team2.name}"
                )

                winner = next(
                    (team.name for team in match.teams if team.winner),
                    "Unknown"
                )
                print(f"Winner: {winner}")

            print("-" * 75)

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":
    inspect_event_matches()
