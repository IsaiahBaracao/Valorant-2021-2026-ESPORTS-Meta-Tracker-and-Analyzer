
import requests
from config import CITO_API_KEY, CITO_BASE_URL


def test_historical_access():

    url = f"{CITO_BASE_URL}/matches/results"

    headers = {
        "x-api-key": CITO_API_KEY
    }

    params = {
        "from": "2020-01-01",
        "to": "2020-12-31",
        "limit": 5,
        "include_games": "false"
    }

    try:
        print("Checking historical match access...")

        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=30
        )

        print("\nStatus code:", response.status_code)

        try:
            data = response.json()
            print("\nAPI RESPONSE:")
            print(data)

        except ValueError:
            print("\nInvalid JSON response:")
            print(response.text[:1000])

    except requests.exceptions.RequestException as error:
        print("\nCONNECTION ERROR:", error)


if __name__ == "__main__":
    test_historical_access()
