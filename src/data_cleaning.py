"""Convert raw API match payloads into normalized match/map/player tables."""
import json
import re
from pathlib import Path
import pandas as pd

from config import RAW_DIR, PROCESSED_DIR

def _number(value):
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace("%", "").replace(",", ""))
    except (TypeError, ValueError):
        return None

def _get_match(record):
    # API may return the match object directly or under a 'match' key.
    return record.get("match", record) if isinstance(record, dict) else {}

def normalize_matches(records: list[dict]):
    match_rows, map_rows, player_rows = [], [], []

    for record in records:
        match = _get_match(record)
        match_id = str(match.get("id") or match.get("match_id") or "")
        if not match_id:
            continue

        date_value = match.get("match_date") or match.get("starts_at")
        year = int(date_value[:4]) if date_value and len(date_value) >= 4 else None
        teams = match.get("teams") or {}
        score = match.get("score") or {}

        match_rows.append({
            "match_id": match_id,
            "match_date": date_value,
            "year": year,
            "event_id": match.get("event_id"),
            "event_name": match.get("event_name"),
            "stage_name": match.get("stage_name"),
            "team1_id": teams.get("team1_id"),
            "team1_name": teams.get("team1_name"),
            "team2_id": teams.get("team2_id"),
            "team2_name": teams.get("team2_name"),
            "team1_series_score": _number(score.get("team1")),
            "team2_series_score": _number(score.get("team2")),
            "winner_team_id": match.get("winner_team_id"),
            "source": "Cito API",
        })

        for map_index, game in enumerate(match.get("games") or [], start=1):
            map_id = str(game.get("game_id") or f"{match_id}_{map_index}")
            map_name = game.get("map")
            s1, s2 = _number(game.get("team1_score")), _number(game.get("team2_score"))
            winner = None
            if s1 is not None and s2 is not None:
                winner = teams.get("team1_id") if s1 > s2 else teams.get("team2_id") if s2 > s1 else None

            map_rows.append({
                "map_record_id": map_id,
                "match_id": match_id,
                "map_number": map_index,
                "map_name": map_name,
                "team1_rounds": s1,
                "team2_rounds": s2,
                "winner_team_id": winner,
            })

            for player in game.get("players") or []:
                player_rows.append({
                    "stat_id": f"{map_id}_{player.get('player_id') or player.get('handle') or len(player_rows)}",
                    "match_id": match_id,
                    "map_record_id": map_id,
                    "player_id": player.get("player_id"),
                    "player_name": player.get("handle") or player.get("name"),
                    "team_name": player.get("team_name") or player.get("team_tag"),
                    "agent": player.get("agent"),
                    "acs": _number(player.get("acs")),
                    "kills": _number(player.get("kills")),
                    "deaths": _number(player.get("deaths")),
                    "assists": _number(player.get("assists")),
                    "adr": _number(player.get("adr")),
                    "kast": _number(player.get("kast")),
                    "headshot_pct": _number(player.get("headshot_pct") or player.get("hs_pct")),
                })

    return (
        pd.DataFrame(match_rows),
        pd.DataFrame(map_rows),
        pd.DataFrame(player_rows),
    )

def clean_file(filename: str):
    path = RAW_DIR / filename
    records = json.loads(path.read_text(encoding="utf-8"))
    matches, maps, players = normalize_matches(records)

    matches.to_csv(PROCESSED_DIR / "matches.csv", index=False)
    maps.to_csv(PROCESSED_DIR / "maps.csv", index=False)
    players.to_csv(PROCESSED_DIR / "player_map_stats.csv", index=False)
    return matches, maps, players

if __name__ == "__main__":
    files = sorted(RAW_DIR.glob("*.json"))
    if not files:
        raise SystemExit("No raw JSON files found in data/raw.")
    m, mp, p = clean_file(files[-1].name)
    print(f"Normalized {len(m)} matches, {len(mp)} maps, {len(p)} player-map rows.")
