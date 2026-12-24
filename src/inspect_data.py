
import pandas as pd
from config import RAW_DIR

files = [
    "sample_matches.csv",
    "sample_players.csv"
]

for filename in files:
    print("\n" + "=" * 50)
    print(f"DATASET: {filename}")
    print("=" * 50)

    path = RAW_DIR / filename

    df = pd.read_csv(path)

    print("\nDataset dimensions:")
    print(df.shape)

    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nFirst five records:")
    print(df.head())

    print("\nMissing values:")
    print(df.isnull().sum())

