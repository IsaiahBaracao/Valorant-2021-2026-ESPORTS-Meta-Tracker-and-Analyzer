
import json
import requests

from config import CITO_API_KEY, CITO_BASE_URL

url = f"{CITO_BASE_URL}/matches/results"

headers = {
    "x-api-key": CITO_API_KEY
}

params = {
    "limit": 5,
    "include_games": "false"
}

response = requests.get(
    url,
    headers=headers,
    params=params,
    timeout=20
)

response.raise_for_status()

data = response.json()

print("\nTOP-LEVEL KEYS:")
print(list(data.keys()))

match_data = data.get("data")

print("\nDATA STRUCTURE:")
print(type(match_data).__name__)

if isinstance(match_data, dict):
    print("Data keys:", list(match_data.keys()))

    matches = match_data.get("matches", [])

elif isinstance(match_data, list):
    matches = match_data

else:
    matches = []

print("\nFIRST MATCH RESPONSE:")
if matches:
    print(json.dumps(matches[0], indent=4))
else:
    print("No matches found.")
