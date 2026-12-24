
import vlrdevapi


def test_vlr():

    print("Connecting to VLR.gg...\n")

    try:
        # Retrieve the first page of completed matches
        results = vlrdevapi.matches.completed(page=1)

        matches = results.matches

        print("CONNECTION SUCCESSFUL!")
        print("Matches retrieved:", len(matches))
        print("More pages available:", results.has_next_page)

        print("\nLATEST COMPLETED MATCHES")
        print("=" * 65)

        for match in matches[:10]:

            team1 = match.team1
            team2 = match.team2

            team1_name = team1.name if team1 else "Unknown"
            team2_name = team2.name if team2 else "Unknown"

            team1_score = team1.score if team1 else "N/A"
            team2_score = team2.score if team2 else "N/A"

            print(f"Event: {match.event}")
            print(
                f"Match: {team1_name} "
                f"{team1_score} - {team2_score} "
                f"{team2_name}"
            )
            print(f"Date: {match.datetime}")
            print("-" * 65)

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":
    test_vlr()
