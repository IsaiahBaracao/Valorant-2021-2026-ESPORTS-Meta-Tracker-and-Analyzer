
import requests
from config import CITO_API_KEY, CITO_BASE_URL


def test_api():

    url = f"{CITO_BASE_URL}/matches/results"

    headers = {
        "x-api-key": CITO_API_KEY
    }

    params = {
        "limit": 5,
        "include_games": "false"
    }

    try:
        print("Connecting to Cito API...")

        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=20
        )

        print("Status code:", response.status_code)

        response.raise_for_status()

        data = response.json()

        print("\nAPI CONNECTION SUCCESSFUL!")

        print("Response success:", data.get("success"))

        # Extract match information
        matches = data.get("data", {}).get("matches", [])

        print("Matches retrieved:", len(matches))

        # Display match information
        print("\nMATCH RESULTS")
        print("=" * 65)

        for match in matches:

            teams = match.get("teams", {})
            score = match.get("score", {})

            event_name = match.get("event_name", "Unknown Event")

            team1 = teams.get("team1_name", "Unknown Team")
            team2 = teams.get("team2_name", "Unknown Team")

            team1_score = score.get("team1", "N/A")
            team2_score = score.get("team2", "N/A")

            match_date = match.get("match_date", "Unknown Date")

            print(f"Event: {event_name}")
            print(f"Match: {team1} {team1_score} - {team2_score} {team2}")
            print(f"Date: {match_date}")
            print("-" * 65)

    except requests.exceptions.HTTPError as error:
        print("\nHTTP ERROR:", error)
        print("API Response:", response.text[:1000])

    except requests.exceptions.RequestException as error:
        print("\nCONNECTION ERROR:", error)

    except ValueError:
        print("\nERROR: API returned invalid JSON.")


if __name__ == "__main__":
    test_api()
