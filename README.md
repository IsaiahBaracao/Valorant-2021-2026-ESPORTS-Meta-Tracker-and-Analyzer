# VALORANT Pro Meta Tracker

A Python/Streamlit analytics project for international VALORANT professional play (2020–2026).

## Scope decisions
- Tournament coverage: international events only.
- Team focus: top eight teams per year (event-level placements will be recorded separately where multiple events occur).
- 2020: First Strike was organized as regional finals, not one global championship. Keep regional results labeled accurately.
- Do not treat missing historical data as zero.
- Do not calculate an agent win rate until each player-map row can be reliably joined to the map's winning team.

**MAKE SURE WHEN RUNNING THE CODE YOU CREATE YOUR OWN ENVIRONMENT**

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


Direct Link: https://valorant-2021-2026-esports-meta-tracker-and-analyzer-mtegopzjd.streamlit.app/
