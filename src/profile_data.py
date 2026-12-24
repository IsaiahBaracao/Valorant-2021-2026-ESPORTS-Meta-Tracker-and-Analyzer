
import pandas as pd
from config import RAW_DIR

def profile_dataset(filename):
    path = RAW_DIR / filename

    print("\n" + "=" * 60)
    print(f"DATASET PROFILE: {filename}")
    print("=" * 60)

    df = pd.read_csv(path)

    print("\n1. Dataset size")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")

    print("\n2. Column information")
    print(df.dtypes)

    print("\n3. Missing values")
    print(df.isnull().sum())

    print("\n4. Duplicate records")
    print(df.duplicated().sum())

    # Detect date columns
    for column in df.columns:
        if "date" in column.lower() or "starts_at" in column.lower():
            dates = pd.to_datetime(df[column], errors="coerce")
            print(f"\n5. Date range: {column}")
            print("Earliest:", dates.min())
            print("Latest:", dates.max())

    # Inspect categorical data
    for column in ["event_name", "patch", "agent", "map_name"]:
        if column in df.columns:
            print(f"\n6. Unique values: {column}")
            print(df[column].value_counts().head(15))


def main():
    profile_dataset("sample_matches.csv")
    profile_dataset("sample_players.csv")


if __name__ == "__main__":
    main()
