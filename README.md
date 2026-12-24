# VALORANT Pro Meta Tracker

A Python/Streamlit analytics project for international VALORANT professional play (2020–2026).

## Scope decisions
- Tournament coverage: international events only.
- Team focus: top eight teams per year (event-level placements will be recorded separately where multiple events occur).
- 2020: First Strike was organized as regional finals, not one global championship. Keep regional results labeled accurately.
- Do not treat missing historical data as zero.
- Do not calculate an agent win rate until each player-map row can be reliably joined to the map's winning team.

## 1. Create a virtual environment (VS Code terminal)

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

## 2. Configure the API

Copy `.env.example` to `.env` and add your Cito API key:

```text
CITO_API_KEY=your_key_here
```

Never commit `.env` or share your API key. Check the provider's current plans and historical-data limits before requesting large date ranges. Public sample CSVs are available, but full deep-history access may be plan-limited.

API documentation: https://docs.citoapi.com/docs/api/valorant/

## 3. Initialize the database

```powershell
python -m src.database
```

## 4. Test a small API request

```powershell
python -m src.data_collection
```

The first test requests only a small January 2026 sample. If it succeeds, inspect `data/raw/api_smoke_test.json`.

## 5. Normalize the data

```powershell
python -m src.data_cleaning
```

## 6. Launch the dashboard

```powershell
streamlit run dashboard/app.py
```

## Current development status

This is the project foundation, not a completed historical dataset. The first iteration establishes folders, configuration, raw API retrieval, normalized CSV outputs, a SQLite schema, and a starter dashboard.

Next implementation priorities:
1. Confirm the actual API response shape against a real sample.
2. Add event metadata and verified international-event classification.
3. Build a reliable event-placement table to determine top eight teams.
4. Join player team IDs to map winners before computing agent win rates.
5. Add composition-level analysis and map-pool validity by date.
6. Investigate a separate 2020 First Strike source.

## Important metric definitions
- Pick rate: agent picks divided by all agent picks in the same filtered sample.
- Agent win rate: maps won by the team using the agent divided by maps where the agent was used. Requires correct team-to-map winner joins.
- Player averages: calculate from map-level observations; report sample size alongside every average.
- Team top-eight status: based on documented event placements, not current rankings or reputation.
