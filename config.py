from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
DATABASE_DIR = DATA_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "valorant_meta.db"

CITO_API_KEY = os.getenv("CITO_API_KEY", "").strip()
CITO_BASE_URL = os.getenv(
    "CITO_BASE_URL",
    "https://api.citoapi.com/api/v1/valorant"
).rstrip("/")

START_YEAR = 2020
END_YEAR = 2026
TOP_TEAMS_PER_YEAR = 8

for folder in (RAW_DIR, PROCESSED_DIR, DATABASE_DIR):
    folder.mkdir(parents=True, exist_ok=True)
