
"""
VALORANT Pro Meta Tracker
Module: Download public sample datasets
"""

import requests
from pathlib import Path

from config import RAW_DIR

SAMPLE_URLS = {
    "sample_matches.csv":
        "https://api.citoapi.com/api/v1/exports/sample/valorant/matches.csv",

    "sample_players.csv":
        "https://api.citoapi.com/api/v1/exports/sample/valorant/players.csv",
}


def download_sample(filename, url):
    print(f"\nDownloading {filename}...")

    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        output_path = RAW_DIR / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(response.content)

        print(f"Successfully saved: {output_path}")
        print(f"File size: {len(response.content):,} bytes")

    except requests.RequestException as error:
        print(f"Download failed: {error}")


def main():
    print("VALORANT DATA COLLECTION")
    print("=" * 35)

    for filename, url in SAMPLE_URLS.items():
        download_sample(filename, url)

    print("\nDownload process completed.")


if __name__ == "__main__":
    main()
