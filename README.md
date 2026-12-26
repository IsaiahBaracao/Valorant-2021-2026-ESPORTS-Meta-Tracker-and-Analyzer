# 🎯 VALORANT Pro Meta Tracker

### Historical Esports Analytics & Competitive Meta Exploration (2021–2026)

[![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit)](https://streamlit.io/)
[![Pandas](https://img.shields.io/badge/Pandas-Data%20Analysis-150458?logo=pandas)](https://pandas.pydata.org/)
[![Plotly](https://img.shields.io/badge/Plotly-Visualization-3F4F75?logo=plotly)](https://plotly.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite)](https://www.sqlite.org/)

**Explore how the competitive VALORANT meta has evolved through professional players, agents, teams, compositions, and maps.**

🔗 **[Open Live Dashboard](https://valorant-2021-2026-esports-meta-tracker-and-analyzer-mtegopzjd.streamlit.app/)**

---

## 📌 Project Overview

The VALORANT Pro Meta Tracker is a historical esports analytics project designed to explore competitive trends across international VALORANT tournaments from 2021 to 2026.

The project focuses on the top eight teams from each included international tournament and examines their competitive performance through player statistics, agent selections, team placements, compositions, and map trends.

Rather than simply presenting match results, the dashboard organizes historical data into interactive visualizations that help users explore patterns in the professional competitive scene.

## 🎯 Research Objectives

- Examine changes in agent selection and competitive popularity.
- Explore professional player performance across tournaments and years.
- Analyze team placements and competitive history.
- Investigate frequently used agent compositions.
- Compare map trends and agent usage.
- Explore how competitive strategies have changed over time.

## 🖥️ Dashboard Features

| Section | Description |
|---|---|
| Overview | Project introduction, headline statistics, and historical trends. |
| Players | Individual performance metrics and leaderboards. |
| Agents | Agent dossiers with official roles and abilities, statistical strengths/weaknesses, map recommendations, and observed agent pairings. |
| Teams | Tournament placements and team history. |
| Compositions | Five-agent lineups and descriptive win-rate analysis. |
| Maps | Map frequency and agent usage patterns. |
| Data & Guide | Dataset coverage, methodology, and interpretation notes. |

### Interactive Filtering

Users can explore the dataset through shared filters:

- Tournament year
- Tournament or event
- Map

The main navigation is displayed across the top of the dashboard, with an icon for each section. Global filters remain in the sidebar.

Filters apply across dashboard pages to make comparisons easier.

## 🧰 Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Pandas | Data manipulation and analysis |
| Plotly | Interactive data visualization |
| Streamlit | Interactive dashboard |
| SQLite | Local database storage |
| Requests | Retrieving external agent and map artwork |

## 📊 Data & Methodology

The project uses a structured historical dataset focused on international tournament performances.

The analytical scope includes:

- Tournament years: 2021–2026
- Team selection: Top eight teams per included international tournament
- Unit of analysis: Primarily player-map records
- Performance indicators: ACS, ADR, KAST, headshot percentage, kills, deaths, and assists, where available.

### Data Interpretation

Several considerations are applied when interpreting results:

- Missing source statistics remain missing rather than being automatically replaced.
- Unplayed maps are excluded from played-map analysis.
- KAST and headshot percentages are presented as percentages.
- Agent and composition win rates are descriptive statistics, not evidence of causation.
- Historical team aliases are not merged without verification.

**Data provenance:** The exact source datasets and their respective attribution should be documented here: [Add verified data source links].

## 🚀 Running the Project Locally

### 1. Clone the repository

```bash
git clone https://github.com/IsaiahBaracao/VALORANT_Pro_Meta_Tracker.git
cd VALORANT_Pro_Meta_Tracker
```

### 2. Create a virtual environment

```bash
py -m venv .venv
```

### 3. Activate the environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Launch the dashboard

```bash
python -m streamlit run dashboard/app.py
```

The application should open in your browser.

**Note:** The project expects its SQLite database to be included in the repository at the configured database path.

## 📁 Project Structure

```text
VALORANT_Pro_Meta_Tracker/
│
├── dashboard/
│   ├── app.py
│   └── pages/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── database/
│
├── src/
│   ├── data_collection.py
│   ├── data_cleaning.py
│   ├── agent_analysis.py
│   ├── map_analysis.py
│   ├── team_analysis.py
│   └── player_analysis.py
│
├── config.py
├── requirements.txt
└── README.md
```

*Directory listing is a project overview; individual files may vary by repository version.*

## ⚠️ Project Scope & Limitations

- This is a historical analytics project, not a live match-tracking service.
- Tournament and statistical coverage depends on the available source records.
- Missing values and historical naming inconsistencies may affect comparisons.
- Descriptive statistical relationships should not automatically be interpreted as causal relationships.

## 👨‍💻 Author

**Isaiah Baracao**

Aspiring Data Scientist interested in statistical analysis, data visualization, and applied analytics.

GitHub: [@IsaiahBaracao](https://github.com/IsaiahBaracao)

---

*This project is an independent fan-made analytics project and is not affiliated with, endorsed by, or sponsored by Riot Games.*


## Strategy & Economy Planner

The dashboard includes a **Planner** tab with an interactive tactical board and a five-player round economy worksheet.

- Choose a map and place agents for Attack or Defense.
- Place ability markers, drag placed markers, draw sight-blocking segments, and test approximate line of sight.
- Export the tactical board as a JSON plan.
- Configure each player's credits, weapon, armor, and utility allowance; review team spend and remaining credits; export the economy worksheet as CSV.

**Line-of-sight limitation:** checks are approximate 2D intersections against blocker segments drawn by the user. They are not a game-engine simulation and do not model true map collision geometry, height differences, smoke, or destructible objects. Map radar artwork is fetched from the community-maintained VALORANT API at runtime. Weapon/armor prices and credit presets are editable planning defaults and should be checked against the current game patch.
