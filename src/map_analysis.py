import pandas as pd

def agent_map_summary(player_stats: pd.DataFrame, min_picks: int = 3):
    if player_stats.empty:
        return pd.DataFrame()
    data = player_stats.dropna(subset=["agent", "map_record_id"]).copy()
    result = data.groupby(["agent", "map_record_id"], as_index=False).agg(
        picks=("agent", "size"),
        avg_acs=("acs", "mean"),
        avg_adr=("adr", "mean"),
        avg_kast=("kast", "mean"),
    )
    return result[result["picks"] >= min_picks]
