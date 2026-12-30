from __future__ import annotations

import sqlite3
import json
import html as html_module
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import DATABASE_PATH


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="VALORANT Pro Meta Tracker",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

RED = "#ff4655"
BG = "#0b0e14"
PANEL = "#141a24"
PANEL_ALT = "#10151e"
TEXT = "#f3f5f8"
MUTED = "#929baa"
GRID = "#283140"


# ============================================================
# THEME
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');

    :root { color-scheme: dark; }
    .stApp {
        background:
            radial-gradient(ellipse at 85% 0%, rgba(255,70,85,.08), transparent 34%),
            #0b0e14;
        color: #f3f5f8;
        font-family: Inter, sans-serif;
    }
    [data-testid="stSidebar"] {
        background: #10151e;
        border-right: 1px solid #283140;
    }
    [data-testid="stSidebar"] > div:first-child {
        height: 100vh;
        overflow-y: auto !important;
        scrollbar-width: thin;
        scrollbar-color: #596579 #10151e;
    }
    [data-testid="stSidebar"] > div:first-child::-webkit-scrollbar { width: 8px; }
    [data-testid="stSidebar"] > div:first-child::-webkit-scrollbar-thumb {
        background: #596579; border-radius: 8px;
    }
    /* Keep Streamlit's generated multipage navigation out of the filter sidebar.
       The app's own icon navigation is rendered across the top of the page. */
    [data-testid="stSidebarNav"],
    [data-testid="stSidebarNavSeparator"] {
        display: none !important;
    }
    h1, h2, h3, h4 {
        font-family: 'Barlow Condensed', sans-serif !important;
        letter-spacing: .35px;
    }
    h1 { font-size: 2.8rem !important; }
    h2 { font-size: 2rem !important; }
    h3 { font-size: 1.45rem !important; }
    [data-testid="stMetric"] {
        background: #141a24;
        border: 1px solid #283140;
        padding: 15px 17px;
        border-radius: 11px;
    }
    [data-testid="stMetricLabel"] {
        color: #929baa !important;
        text-transform: uppercase;
        letter-spacing: .8px;
        font-size: .72rem !important;
    }
    [data-testid="stMetricValue"] {
        font-family: 'Barlow Condensed', sans-serif;
        font-size: 2rem !important;
    }
    .hero {
        background: linear-gradient(110deg, rgba(255,70,85,.20), rgba(20,26,36,.96) 54%, #141a24);
        border: 1px solid #34303a;
        border-left: 4px solid #ff4655;
        padding: 25px 28px;
        border-radius: 13px;
        margin: 4px 0 22px 0;
    }
    .eyebrow, .section-kicker {
        color: #ff4655;
        font-size: .72rem;
        font-weight: 800;
        letter-spacing: 1.8px;
        text-transform: uppercase;
    }
    .hero-title {
        font-family: 'Barlow Condensed', sans-serif;
        font-size: 2.65rem;
        line-height: 1.08;
        font-weight: 800;
        margin: 5px 0;
    }
    .hero-sub { color: #b7bfca; font-size: .92rem; }
    .section-kicker { margin-bottom: 3px; }
    .small-note { color: #929baa; font-size: .78rem; }
    div[data-testid="stDataFrame"] {
        border: 1px solid #283140;
        border-radius: 9px;
    }
    .stButton > button {
        border-radius: 7px;
        border: 1px solid #394455;
    }
    [data-testid="stTabs"] button { font-weight: 600; }
    hr { border-color: #283140; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# DATABASE ACCESS
# ============================================================

@st.cache_data(ttl=300, show_spinner="Loading historical tournament data...")
def load_data(db_path: str):
    path = Path(db_path)
    if not path.exists():
        raise FileNotFoundError(f"Database not found: {path}")

    connection = sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro",
        uri=True,
    )

    try:
        table_names = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        required = {
            "events",
            "matches",
            "maps",
            "player_map_stats",
            "team_event_results",
        }
        missing = required - table_names
        if missing:
            raise RuntimeError(
                "Missing required database tables: "
                + ", ".join(sorted(missing))
            )

        # The database schema uses map_record_id, team_name and *_rounds.
        # Team map wins are derived from player team names and match team IDs.
        players = pd.read_sql_query(
            """
            SELECT
                p.stat_id,
                p.match_id,
                p.map_record_id,
                p.player_id,
                p.player_name,
                p.team_name,
                p.agent,
                p.acs,
                p.kills,
                p.deaths,
                p.assists,
                p.adr,
                p.kast,
                p.headshot_pct,

                mp.map_name,
                mp.map_number,
                mp.team1_rounds,
                mp.team2_rounds,
                mp.winner_team_id AS map_winner_team_id,

                mt.match_date,
                mt.year,
                mt.event_id,
                mt.event_name,
                mt.stage_name,
                mt.team1_id AS match_team1_id,
                mt.team1_name AS match_team1_name,
                mt.team2_id AS match_team2_id,
                mt.team2_name AS match_team2_name,
                mt.team1_series_score,
                mt.team2_series_score,

                CASE
                    WHEN p.team_name = mt.team1_name
                         AND mp.winner_team_id = mt.team1_id THEN 1
                    WHEN p.team_name = mt.team2_name
                         AND mp.winner_team_id = mt.team2_id THEN 1
                    WHEN p.team_name = mt.team1_name
                         AND mp.winner_team_id = mt.team2_id THEN 0
                    WHEN p.team_name = mt.team2_name
                         AND mp.winner_team_id = mt.team1_id THEN 0
                    ELSE NULL
                END AS won_map

            FROM player_map_stats AS p
            LEFT JOIN maps AS mp
                ON p.map_record_id = mp.map_record_id
            LEFT JOIN matches AS mt
                ON mp.match_id = mt.match_id
            """,
            connection,
        )

        placements = pd.read_sql_query(
            """
            SELECT
                result_id,
                year,
                event_name,
                team_name,
                final_placement,
                qualification_scope,
                source
            FROM team_event_results
            """,
            connection,
        )

        events = pd.read_sql_query(
            "SELECT event_id, event_name, year, start_date, end_date FROM events",
            connection,
        )

        counts = {
            "events": int(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]),
            "matches": int(connection.execute("SELECT COUNT(*) FROM matches").fetchone()[0]),
            "maps": int(connection.execute("SELECT COUNT(*) FROM maps").fetchone()[0]),
            "player_rows": int(connection.execute("SELECT COUNT(*) FROM player_map_stats").fetchone()[0]),
            "placements": int(connection.execute("SELECT COUNT(*) FROM team_event_results").fetchone()[0]),
        }

        return players, placements, events, counts
    finally:
        connection.close()


@st.cache_data(ttl=86400, show_spinner=False)
def load_artwork():
    agent_images: dict[str, str] = {}
    map_images: dict[str, str] = {}

    try:
        response = requests.get(
            "https://valorant-api.com/v1/agents?isPlayableCharacter=true",
            timeout=8,
        )
        response.raise_for_status()
        for agent in response.json().get("data", []):
            name = agent.get("displayName")
            image = agent.get("fullPortrait") or agent.get("bustPortrait") or agent.get("displayIcon")
            if name and image:
                agent_images[name.casefold()] = image
    except Exception:
        pass

    try:
        response = requests.get("https://valorant-api.com/v1/maps", timeout=8)
        response.raise_for_status()
        for game_map in response.json().get("data", []):
            name = game_map.get("displayName")
            image = game_map.get("listViewIcon") or game_map.get("splash") or game_map.get("displayIcon")
            if name and image:
                map_images[name.casefold()] = image
    except Exception:
        pass

    return agent_images, map_images




def format_ability_description(description: str) -> str:
    """Safely render VALORANT API custom text tags as readable formatted HTML."""
    if not description:
        return "Description unavailable."

    tag_html = {
        "whitebold": "<strong>",
        "debuffred": '<span style="color:#ff7883;font-weight:700">',
        "green": '<span style="color:#55c98a;font-weight:700">',
    }
    closing_html = {
        "whitebold": "</strong>",
        "debuffred": "</span>",
        "green": "</span>",
    }
    parts = re.split(r"(<\/?[a-zA-Z]+>|</>)", str(description))
    stack = []
    output = []
    for part in parts:
        if not part:
            continue
        if part == "</>":
            if stack:
                output.append(closing_html[stack.pop()])
        elif part.startswith("<") and part.endswith(">"):
            tag = part[1:-1].lower()
            if tag in tag_html:
                output.append(tag_html[tag])
                stack.append(tag)
            elif tag.startswith("/") and tag[1:] in closing_html:
                name = tag[1:]
                if name in stack:
                    # Close nested formatting safely through the matching tag.
                    while stack:
                        opened = stack.pop()
                        output.append(closing_html[opened])
                        if opened == name:
                            break
            else:
                output.append(html_module.escape(part))
        else:
            output.append(html_module.escape(part))
    while stack:
        output.append(closing_html[stack.pop()])
    return "".join(output)


@st.cache_data(ttl=86400, show_spinner=False)
def load_agent_details():
    """Fetch official agent descriptions, roles, and ability names when available."""
    details = {}
    try:
        response = requests.get(
            "https://valorant-api.com/v1/agents?isPlayableCharacter=true",
            timeout=8,
        )
        response.raise_for_status()
        for item in response.json().get("data", []):
            name = item.get("displayName")
            if not name:
                continue
            abilities = [
                {
                    "name": ability.get("displayName"),
                    "description": ability.get("description"),
                    "icon": ability.get("displayIcon") or ability.get("slot") or "",
                }
                for ability in item.get("abilities", [])
                if ability.get("displayName")
            ]
            role = item.get("role") or {}
            details[name.casefold()] = {
                "description": item.get("description") or "",
                "role": role.get("displayName") or "Role unavailable",
                "role_description": role.get("description") or "",
                "abilities": abilities,
            }
    except Exception:
        pass
    return details



@st.cache_data(ttl=86400, show_spinner=False)
def load_map_minimaps():
    """Return official top-down radar images keyed by map display name."""
    minimaps = {}
    try:
        response = requests.get("https://valorant-api.com/v1/maps", timeout=10)
        response.raise_for_status()
        for item in response.json().get("data", []):
            name = item.get("displayName")
            image = item.get("displayIcon")
            if name and image:
                minimaps[name.casefold()] = image
    except Exception:
        pass
    return minimaps



def render_strategy_board(map_name: str, map_image: str | None,
                          agent_options: list[str],
                          agent_abilities: dict[str, list[str]],
                          agent_images: dict[str, str] | None = None,
                          ability_icons: dict[str, dict[str, str]] | None = None):
    """Interactive tactical board with agent portraits, team vision cones and drawing tools."""
    payload = {
        "mapName": map_name,
        "mapImage": map_image or "",
        "agentOptions": agent_options,
        "agentAbilities": agent_abilities,
        "agentImages": agent_images or {},
        "abilityIcons": ability_icons or {},
        "agentName": agent_options[0] if agent_options else "Agent",
        "agentSide": "Attack",
        "abilityName": (agent_abilities.get(agent_options[0], [
            "Basic Ability 1", "Basic Ability 2", "Signature Ability", "Ultimate Ability"
        ])[0] if agent_options else "Basic Ability 1"),
    }
    payload_json = json.dumps(payload).replace("</", "<\\/")
    html = r"""<!doctype html>
<html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;background:#0b0e14;color:#edf1f7;font:13px Inter,Arial,sans-serif}
.shell{border:1px solid #303a49;border-radius:14px;overflow:hidden;background:#10151e}
.toolbar{display:flex;flex-direction:column;gap:8px;padding:10px;background:linear-gradient(110deg,#192231,#141a24);border-bottom:1px solid #303a49}
.row{display:flex;flex-wrap:wrap;gap:12px;align-items:center}
.group{display:flex;align-items:center;gap:6px;padding-right:12px;border-right:1px solid #303a49}
.group:last-child{border-right:none}
.label{font-size:9px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:#8a94a6;margin-right:4px}
.tool{border:1px solid #3a4658;background:#202a39;color:#e8edf5;border-radius:6px;padding:6px 10px;cursor:pointer;font-weight:600;font-size:11px;white-space:nowrap}
.tool:hover{border-color:#ff6975}.tool.active{border-color:#ff4655;background:#51232d;color:#fff}
select{background:#1a2230;color:#edf1f7;border:1px solid #3a4658;border-radius:6px;padding:5px;font-size:11px;min-width:100px}
.hint{color:#aab4c2;font-size:11px;margin-left:auto}
.viewport{height:600px;overflow:auto;padding:8px;background:#0d121a}
.stage{width:100%;min-width:600px;display:flex;justify-content:center;align-items:flex-start}
canvas{display:block;width:100%;height:auto;max-width:1100px;background:#111923;border:1px solid #354152;border-radius:9px;touch-action:none}
.legend{display:flex;gap:14px;flex-wrap:wrap;padding:8px 12px;color:#aeb8c7;font-size:11px;border-top:1px solid #303a49}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px}
</style></head><body><div class="shell">
<div class="toolbar">
 <div class="row">
  <div class="group"><span class="label">Tools</span>
   <button class="tool active" data-tool="select">↖ Select</button>
   <button class="tool" data-tool="agent">♟ Agent</button>
   <button class="tool" data-tool="ability">☣ Utility</button>
   <button class="tool" data-tool="wall">▰ Wall</button>
   <button class="tool" data-tool="arrow">➜ Arrow</button>
   <button class="tool" data-tool="draw">✎ Draw</button>
  </div>
  <div class="group"><span class="label">Zoom</span>
   <button class="tool" id="zoomOut">－</button>
   <button class="tool" id="resetZoom">100%</button>
   <button class="tool" id="zoomIn">＋</button>
  </div>
 </div>
 <div class="row" style="margin-top:4px;padding-top:8px;border-top:1px solid #ffffff0a">
  <div class="group"><span class="label">Perspective</span>
   <select id="viewSelect"><option value="Attack">Attacker POV</option><option value="Defense">Defender POV</option></select>
   <select id="attackerSpawnEdge" title="Map edge for Attacker spawn"><option value="left">Left</option><option value="right">Right</option><option value="top">Top</option><option value="bottom" selected>Bottom</option></select>
   <select id="defenderSpawnEdge" title="Map edge for Defender spawn"><option value="left">Left</option><option value="right">Right</option><option value="top" selected>Top</option><option value="bottom">Bottom</option></select>
  </div>
  <div class="group"><span class="label">Active Agent</span>
   <select id="agentSelect"></select>
   <select id="sideSelect"><option value="Attack">Attacker</option><option value="Defense">Defender</option></select>
   <select id="abilitySelect"></select>
   <span id="abilityIconPreview" style="display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px"></span>
  </div>
  <div class="group">
   <button class="tool" id="rotateAgent" title="Rotate selected agent vision">↻</button>
   <button class="tool" id="undo">↶</button>
   <button class="tool" id="clear">⌫ Clear</button>
   <button class="tool" id="export">⇩ Export</button>
  </div>
  <span class="hint" id="hint">Select a tool to begin</span>
 </div>
</div>
<div class="viewport" id="viewport"><div class="stage" id="stage"><canvas id="board" width="1000" height="760"></canvas></div></div>
<div class="legend"><span><i class="dot" style="background:#ff4655"></i>Attacker vision</span><span><i class="dot" style="background:#55a8ff"></i>Defender vision</span><span>▰ Walls block vision</span><span>➜ Rotation / movement arrow</span><span>☁ Smoke cloud · red = attacker / blue = defender</span><span>✦ Ability icon</span></div>
</div>
<script>
const cfg=__PAYLOAD__;
const canvas=document.getElementById('board'),ctx=canvas.getContext('2d');
const viewport=document.getElementById('viewport'),stage=document.getElementById('stage');
const agentSelect=document.getElementById('agentSelect'),sideSelect=document.getElementById('sideSelect'),abilitySelect=document.getElementById('abilitySelect');
(cfg.agentOptions||[]).forEach(n=>{let o=document.createElement('option');o.value=n;o.textContent='♟ '+n;agentSelect.appendChild(o)});
let cfgAgent=cfg.agentName, zoom=1, view='Attack';
// Set default spawn edges: attacker at bottom, defender at top for intuitive POV switching
const attackerSpawnEdge=document.getElementById('attackerSpawnEdge'),defenderSpawnEdge=document.getElementById('defenderSpawnEdge');
attackerSpawnEdge.value='bottom';
defenderSpawnEdge.value='top';
const abilityIconPreview=document.getElementById('abilityIconPreview'),abilityIconImages={};Object.values(cfg.abilityIcons||{}).forEach(group=>Object.values(group||{}).forEach(url=>{if(typeof url==='string'&&url.startsWith('http')&&!abilityIconImages[url]){let im=new Image();im.onload=()=>{updateAbilityPreview();draw()};im.src=url;abilityIconImages[url]=im}}));
function selectedAbilityIcon(){return (cfg.abilityIcons?.[cfgAgent]||{})[abilitySelect.value]||''}
function updateAbilityPreview(){let url=selectedAbilityIcon(),im=abilityIconImages[url];abilityIconPreview.innerHTML='';if(im&&im.complete&&im.naturalWidth){let el=document.createElement('img');el.src=url;el.style='width:28px;height:28px;object-fit:contain';abilityIconPreview.appendChild(el)}else abilityIconPreview.textContent=abilityGlyph(abilitySelect.value)}
function abilitiesFor(){let a=cfg.agentAbilities[cfgAgent]||['Basic Ability 1','Basic Ability 2','Signature Ability','Ultimate Ability'];abilitySelect.innerHTML='';a.forEach((n,i)=>{let o=document.createElement('option');o.value=n;let glyph=['◈','◇','✦','✹'][i]||'✦';o.textContent=glyph+' '+n;abilitySelect.appendChild(o)});updateAbilityPreview()}
abilitySelect.addEventListener('change',updateAbilityPreview);
agentSelect.addEventListener('change',()=>{cfgAgent=agentSelect.value;abilitiesFor()});abilitiesFor();
document.getElementById('viewSelect').addEventListener('change',e=>{view=e.target.value;applyRotation();draw()});
function applyRotation(){const a=view==='Defense'?Math.PI:0;canvas.style.transform=`rotate(${a}rad)`}
function orientationKey(){return key+'_spawn_edges'}
function edgeRotation(edge){return ({left:-Math.PI/2,right:Math.PI/2,top:Math.PI,bottom:0})[edge]??0}
function currentRotation(){return edgeRotation(view==='Attack'?attackerSpawnEdge.value:defenderSpawnEdge.value)}
function saveSpawnEdges(){try{localStorage.setItem(orientationKey(),JSON.stringify({attacker:attackerSpawnEdge.value,defender:defenderSpawnEdge.value}))}catch(e){}}
try{const savedEdges=JSON.parse(localStorage.getItem(orientationKey())||'null');if(savedEdges){if(['left','right','top','bottom'].includes(savedEdges.attacker))attackerSpawnEdge.value=savedEdges.attacker;if(['left','right','top','bottom'].includes(savedEdges.defender))defenderSpawnEdge.value=savedEdges.defender}}catch(e){}
attackerSpawnEdge.addEventListener('change',()=>{saveSpawnEdges();draw()});defenderSpawnEdge.addEventListener('change',()=>{saveSpawnEdges();draw()});
const images={};Object.entries(cfg.agentImages||{}).forEach(([name,url])=>{let im=new Image();im.crossOrigin='anonymous';im.onload=draw;im.src=url;images[name.toLowerCase()]=im});
const key='valorant_strategy_'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'_');
const mapImg=new Image();let mapReady=false;if(cfg.mapImage){mapImg.onload=()=>{mapReady=true;draw()};mapImg.src=cfg.mapImage}
let tool='select',agents=[],abilities=[],walls=[],arrows=[],strokes=[],pending=null,drag=null,undoStack=[],selected=null,anim=0;
function snap(){undoStack.push(JSON.stringify({agents,abilities,walls,arrows,strokes}));if(undoStack.length>50)undoStack.shift()}
function restore(){if(!undoStack.length)return;let d=JSON.parse(undoStack.pop());({agents,abilities,walls,arrows,strokes}=d);draw()}
function setTool(t){tool=t;pending=null;document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('active',b.dataset.tool===t));let tips={select:'Drag agents and utility markers. Select an agent, then rotate its vision cone.',agent:'Click to place the selected agent portrait.',ability:'Choose an ability, then click to place its visual marker. Smoke abilities appear as team-coloured cloud zones.',wall:'Click two points to place a wall; vision cones stop at these walls.',arrow:'Drag to draw a directional arrow.',draw:'Drag to sketch freely on the map.'};document.getElementById('hint').textContent=tips[t]||'';draw()}
document.querySelectorAll('[data-tool]').forEach(b=>b.addEventListener('click',()=>setTool(b.dataset.tool)));
function fit(){let a=Math.abs(currentRotation()),quarter=Math.abs(a-Math.PI/2)<.001||Math.abs(a-3*Math.PI/2)<.001;let maxW=quarter?720:960,maxH=quarter?960:720;if(mapReady){let s=Math.min(maxW/mapImg.width,maxH/mapImg.height);let w=mapImg.width*s,h=mapImg.height*s;return{x:(1000-w)/2,y:(760-h)/2,w,h}}return{x:(1000-maxW)/2,y:(760-maxH)/2,w:maxW,h:maxH}}
function point(e){let r=canvas.getBoundingClientRect(),sx=(e.clientX-r.left)*1000/r.width,sy=(e.clientY-r.top)*760/r.height,a=-currentRotation(),dx=sx-500,dy=sy-380,c=Math.cos(a),sn=Math.sin(a);return{x:500+dx*c-dy*sn,y:380+dx*sn+dy*c}}
function inside(p){let r=fit();return p.x>=r.x&&p.x<=r.x+r.w&&p.y>=r.y&&p.y<=r.y+r.h}
function dist(a,b){return Math.hypot(a.x-b.x,a.y-b.y)}
function hit(p){for(let i=agents.length-1;i>=0;i--)if(dist(p,agents[i])<24)return{type:'agent',i};for(let i=abilities.length-1;i>=0;i--)if(dist(p,abilities[i])<20)return{type:'ability',i};return null}
function cross(a,b,c,d){
function cross(a, b, c, d) {
    const den =
        (b.x - a.x) * (d.y - c.y) -
        (b.y - a.y) * (d.x - c.x);

    if (Math.abs(den) < 0.0001) return null;

    const t =
        ((c.x - a.x) * (d.y - c.y) -
         (c.y - a.y) * (d.x - c.x)) / den;

    const u =
        ((c.x - a.x) * (b.y - a.y) -
         (c.y - a.y) * (b.x - a.x)) / den;

    if (t >= 0 && t <= 1 && u >= 0 && u <= 1) {
        return {
            x: a.x + t * (b.x - a.x),
            y: a.y + t * (b.y - a.y),
            t,
            u
        };
    }

    return null;
}

function rayHit(a, b) {
    let best = null;

    for (const wall of walls) {
        const intersection = cross(a, b, wall.a, wall.b);

        if (
            intersection &&
            (!best || intersection.t < best.t)
        ) {
            best = intersection;
        }
    }

    return best;
}

function cone(a) {
    const attack = a.side === "Attack";

    const color = attack
        ? "rgba(255,70,85,0.18)"
        : "rgba(85,168,255,0.18)";

    const edge = attack
        ? "rgba(255,70,85,0.55)"
        : "rgba(85,168,255,0.55)";

    const radius = 800;
    const halfAngle = Math.PI / 8;
    const angle = a.angle || 0;

    ctx.beginPath();
    ctx.moveTo(a.x, a.y);

    const steps = 40;

    for (let i = 0; i <= steps; i++) {
        const rayAngle =
            angle - halfAngle +
            (i / steps) * halfAngle * 2;

        const endpoint = {
            x: a.x + Math.cos(rayAngle) * radius,
            y: a.y + Math.sin(rayAngle) * radius
        };

        const intersection = rayHit(a, endpoint);
        const point = intersection || endpoint;

        ctx.lineTo(point.x, point.y);
    }

    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();

    ctx.strokeStyle = edge;
    ctx.lineWidth = 1;
    ctx.stroke();
}

function drawAgent(a){let im=images[(a.name||'').toLowerCase()];ctx.save();ctx.beginPath();ctx.arc(a.x,a.y,19,0,Math.PI*2);ctx.clip();if(im&&im.complete&&im.naturalWidth)ctx.drawImage(im,a.x-19,a.y-19,38,38);else{ctx.fillStyle='#263448';ctx.fillRect(a.x-19,a.y-19,38,38);ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.name.slice(0,3).toUpperCase(),a.x,a.y+4)}ctx.restore();ctx.beginPath();ctx.arc(a.x,a.y,19,0,Math.PI*2);ctx.strokeStyle=a.side==='Attack'?'#ff4655':'#55a8ff';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.name,a.x,a.y+34)}
function abilityGlyph(name){let n=(name||'').toLowerCase();if(/smoke|cloud|dark cover|nebula|veil|screen/.test(n))return '☁';if(/flash|blind|dizzy|reveal|recon|haunt|spycam/.test(n))return '◉';if(/wall|barrier|orbital|molly|incendiary|fire|snake bite|aftershock/.test(n))return '▰';if(/dash|teleport|gatecrash|satchel|updraft/.test(n))return '➤';if(/heal|resurrect|revive/.test(n))return '✚';return '✦'}
function drawSmoke(a){
 let attack=a.side==='Attack',main=attack?'rgba(255,70,85,.34)':'rgba(65,155,255,.34)',edge=attack?'rgba(255,70,85,.95)':'rgba(65,155,255,.95)',streak=attack?'rgba(255,70,85,.82)':'rgba(65,155,255,.82)';
 let pulse=1+Math.sin(anim/13+a.phase)*.035,rx=43*pulse,ry=32*pulse;
 ctx.save();ctx.translate(a.x,a.y);ctx.scale(1,0.88);
 // Soft cloud body built from overlapping translucent lobes.
 ctx.fillStyle=main;ctx.strokeStyle=edge;ctx.lineWidth=2.2;ctx.beginPath();
 [[-22,4,22],[-9,-12,23],[13,-11,22],[25,5,19],[3,12,27],[-27,-7,16]].forEach(([x,y,r])=>{ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,Math.PI*2)});ctx.fill();ctx.stroke();
 // Team-coloured streaks make smoke ownership obvious at a glance.
 ctx.strokeStyle=streak;ctx.lineWidth=3;ctx.lineCap='round';
 for(let i=0;i<4;i++){let y=-19+i*12,shift=Math.sin(anim/17+a.phase+i)*5;ctx.beginPath();ctx.moveTo(-29+shift,y+5);ctx.bezierCurveTo(-14+shift,y-7,8+shift,y+10,29+shift,y-3);ctx.stroke()}
 ctx.restore();
}
function drawAbility(a){let smoke=/smoke|cloud|dark cover|nebula|veil|screen/.test((a.ability||'').toLowerCase());if(smoke){drawSmoke(a);ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.agent+' · '+a.ability,a.x,a.y+52);return}
 let pulse=3+Math.sin(anim/5+a.phase)*4,attack=a.side==='Attack',color=attack?'#ff4655':'#55a8ff';ctx.strokeStyle=attack?'rgba(255,70,85,.7)':'rgba(85,168,255,.7)';ctx.lineWidth=2;ctx.beginPath();ctx.arc(a.x,a.y,15+pulse,0,Math.PI*2);ctx.stroke();ctx.fillStyle=color;ctx.beginPath();ctx.arc(a.x,a.y,14,0,Math.PI*2);ctx.fill();let iconUrl=(cfg.abilityIcons?.[a.agent]||{})[a.ability],icon=abilityIconImages[iconUrl];if(icon&&icon.complete&&icon.naturalWidth)ctx.drawImage(icon,a.x-10,a.y-10,20,20);else{ctx.fillStyle='#fff';ctx.font='bold 16px Arial';ctx.textAlign='center';ctx.fillText(abilityGlyph(a.ability),a.x,a.y+5)}ctx.font='11px Arial';ctx.fillText(a.agent+' · '+a.ability,a.x,a.y+31)}
function draw(){
 ctx.clearRect(0,0,1000,760);ctx.fillStyle='#111923';ctx.fillRect(0,0,1000,760);
 // Rotate the complete tactical board so the selected team's spawn edge is at the bottom and its approach faces upward.
 ctx.save();ctx.translate(500,380);ctx.rotate(currentRotation());ctx.translate(-500,-380);
 let r=fit();if(mapReady)ctx.drawImage(mapImg,r.x,r.y,r.w,r.h);else{ctx.fillStyle='#202b39';ctx.fillRect(r.x,r.y,r.w,r.h);ctx.strokeStyle='#39485b';for(let x=r.x;x<r.x+r.w;x+=48){ctx.beginPath();ctx.moveTo(x,r.y);ctx.lineTo(x,r.y+r.h);ctx.stroke()}for(let y=r.y;y<r.y+r.h;y+=48){ctx.beginPath();ctx.moveTo(r.x,y);ctx.lineTo(r.x+r.w,y);ctx.stroke()}ctx.fillStyle='#d5dce7';ctx.font='bold 24px Arial';ctx.textAlign='center';ctx.fillText(cfg.mapName+' · map image unavailable',500,370)}
 agents.forEach(cone);
 walls.forEach(w=>{ctx.strokeStyle='#f6c66b';ctx.lineWidth=9;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(w.a.x,w.a.y);ctx.lineTo(w.b.x,w.b.y);ctx.stroke();ctx.strokeStyle='#4c3820';ctx.lineWidth=2;ctx.stroke()});
 arrows.forEach(a=>{ctx.strokeStyle='#f4f6fa';ctx.fillStyle='#f4f6fa';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(a.a.x,a.a.y);ctx.lineTo(a.b.x,a.b.y);ctx.stroke();let ang=Math.atan2(a.b.y-a.a.y,a.b.x-a.a.x);ctx.beginPath();ctx.moveTo(a.b.x,a.b.y);ctx.lineTo(a.b.x-16*Math.cos(ang-.45),a.b.y-16*Math.sin(ang-.45));ctx.lineTo(a.b.x-16*Math.cos(ang+.45),a.b.y-16*Math.sin(ang+.45));ctx.closePath();ctx.fill()});
 strokes.forEach(s=>{ctx.strokeStyle=s.color;ctx.lineWidth=4;ctx.lineCap='round';ctx.beginPath();s.points.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.stroke()});
 abilities.forEach(drawAbility);agents.forEach(drawAgent);if(pending){ctx.fillStyle='#ffcf70';ctx.beginPath();ctx.arc(pending.x,pending.y,5,0,Math.PI*2);ctx.fill()}
 ctx.restore();
 ctx.fillStyle=view==='Attack'?'rgba(255,70,85,.13)':'rgba(85,168,255,.13)';ctx.fillRect(0,0,1000,30);ctx.fillStyle='#fff';ctx.font='bold 13px Arial';ctx.textAlign='left';ctx.fillText(view==='Attack'?'⚔ ATTACKER POV · SPAWN AT BOTTOM':'🛡 DEFENDER POV · SPAWN AT BOTTOM',18,20);
 try{localStorage.setItem(key,JSON.stringify({agents,abilities,walls,arrows,strokes}))}catch(e){}
}
try{let s=JSON.parse(localStorage.getItem(key)||'null');if(s){agents=s.agents||[];abilities=s.abilities||[];walls=s.walls||[];arrows=s.arrows||[];strokes=s.strokes||[]}}catch(e){}
canvas.addEventListener('pointerdown',e=>{let p=point(e);if(!inside(p))return;
if(tool==='select'){let h=hit(p);if(h){selected=h.type==='agent'?agents[h.i]:null;drag={...h};snap();canvas.setPointerCapture(e.pointerId)}return}
if(tool==='agent'){snap();// Initialize angle based on view: Attack starts pointing "up" (toward map top), Defense starts pointing " down"const initialAngle = view==='Attack'?-Math.PI/2:Math.PI/2;agents.push({name:cfgAgent,side:sideSelect.value,x:p.x,y:p.y,angle:initialAngle});selected=agents[agents.length-1];draw();return}
if(tool==='ability'){snap();abilities.push({agent:cfgAgent,ability:abilitySelect.value,side:sideSelect.value,x:p.x,y:p.y,phase:Math.random()*6});draw();return}
if(tool==='wall'){if(!pending){pending=p;draw()}else{snap();walls.push({a:pending,b:p});pending=null;draw()}return}
if(tool==='arrow'){pending=p;drag={type:'arrow',start:p};canvas.setPointerCapture(e.pointerId);return}
if(tool==='draw'){snap();strokes.push({color:sideSelect.value==='Attack'?'#ff6975':'#6ebaff',points:[p]});drag={type:'draw',i:strokes.length-1};canvas.setPointerCapture(e.pointerId);return}});
canvas.addEventListener('pointermove',e=>{let p=point(e);if(!drag)return;if(drag.type==='agent'||drag.type==='ability'){let a=(drag.type==='agent'?agents:abilities)[drag.i];a.x=p.x;a.y=p.y;draw()}else if(drag.type==='arrow'){draw();ctx.strokeStyle='#fff';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(drag.start.x,drag.start.y);ctx.lineTo(p.x,p.y);ctx.stroke()}else if(drag.type==='draw'){strokes[drag.i].points.push(p);draw()}});
canvas.addEventListener('pointerup',e=>{if(drag&&drag.type==='arrow'){let p=point(e);snap();arrows.push({a:drag.start,b:p});draw()}drag=null});
document.getElementById('rotateAgent').onclick=()=>{if(selected){selected.angle=(selected.angle||0)+Math.PI/12;draw()}else document.getElementById('hint').textContent='Select an agent marker first, then rotate its cone.'};
document.getElementById('undo').onclick=restore;document.getElementById('clear').onclick=()=>{snap();agents=[];abilities=[];walls=[];arrows=[];strokes=[];selected=null;draw()};
function setZoom(v){zoom=Math.max(.65,Math.min(2.2,v));canvas.style.width=(100*zoom)+'%';canvas.style.maxWidth='none';stage.style.width=(100*zoom)+'%';document.getElementById('hint').textContent='Zoom '+Math.round(zoom*100)+'% · scroll the map area to pan.'}
document.getElementById('zoomIn').onclick=()=>setZoom(zoom+.15);document.getElementById('zoomOut').onclick=()=>setZoom(zoom-.15);document.getElementById('resetZoom').onclick=()=>{setZoom(1);viewport.scrollTo(0,0)};
document.getElementById('export').onclick=()=>{let data={map:cfg.mapName,view,spawnEdges:{attacker:attackerSpawnEdge.value,defender:defenderSpawnEdge.value},exportedAt:new Date().toISOString(),agents,abilities,walls,arrows,drawings:strokes,notice:'Vision cones now trace walls for realistic LOS approximation. They stop at drawn wall segments; official game collision geometry is not embedded and cones may not perfectly match in-game hitboxes. Use Attacker/Defender POV switch to rotate the map.'};let blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='valorant-'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'-strategy.json';a.click();URL.revokeObjectURL(a.href)};
function animate(){anim++;if(abilities.length)draw();requestAnimationFrame(animate)}draw();animate();
</script></body></html>"""
    html = html.replace("__PAYLOAD__", payload_json)
    components.html(html, height=820, scrolling=False)

def numeric_columns(data: pd.DataFrame) -> pd.DataFrame:
    data = data.copy()
    for column in [
        "year", "acs", "adr", "kast", "headshot_pct",
        "kills", "deaths", "assists", "team1_rounds", "team2_rounds",
    ]:
        if column in data.columns:
            data[column] = pd.to_numeric(data[column], errors="coerce")

    # Stored values are fractions (e.g. 0.71); display values are percentages.
    for column in ["kast", "headshot_pct"]:
        if column in data.columns:
            non_null = data[column].dropna()
            if not non_null.empty and non_null.median() <= 1:
                data[column] = data[column] * 100

    return data


# ============================================================
# DISPLAY HELPERS
# ============================================================

def heading(kicker: str, title: str, subtitle: str = ""):
    st.markdown(f'<div class="section-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.subheader(title)
    if subtitle:
        st.caption(subtitle)


def chart_style(fig, height: int = 360):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#dce2eb", family="Inter"),
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", y=1.12),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID),
    )
    return fig


def safe_mean(series):
    values = pd.to_numeric(series, errors="coerce").dropna()
    return float(values.mean()) if not values.empty else None


def fmt(value, digits=1, suffix=""):
    return f"{value:.{digits}f}{suffix}" if value is not None and pd.notna(value) else "—"


def unique_count(data: pd.DataFrame, column: str) -> int:
    return int(data[column].nunique()) if column in data.columns else 0


def top8_players(data: pd.DataFrame, placement_data: pd.DataFrame) -> pd.DataFrame:
    """Restrict player rows to the seeded international top-eight teams per event."""
    if data.empty or placement_data.empty:
        return data.iloc[0:0].copy()

    top8 = placement_data.copy()
    if "qualification_scope" in top8.columns:
        top8 = top8[
            top8["qualification_scope"].astype(str).eq("international_top_8")
        ]

    keys = top8[["year", "event_name", "team_name"]].drop_duplicates()
    result = data.merge(
        keys,
        on=["year", "event_name", "team_name"],
        how="inner",
        validate="many_to_one",
    )
    return result


def player_map_counts(data: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    return (
        data.groupby(group_columns, dropna=False)
        .agg(
            Maps=("map_record_id", "nunique"),
            ACS=("acs", "mean"),
            ADR=("adr", "mean"),
            KAST=("kast", "mean"),
            HS=("headshot_pct", "mean"),
            Kills=("kills", "mean"),
            Deaths=("deaths", "mean"),
            Assists=("assists", "mean"),
        )
        .reset_index()
    )


def add_image_if_available(url: str | None, width: int | None = None):
    if url:
        st.image(url, width=width, use_container_width=width is None)


# ============================================================
# LOAD
# ============================================================

try:
    raw_players, placements, events, db_counts = load_data(str(DATABASE_PATH))
except Exception as error:
    st.error(f"Could not load the tracker database: {error}")
    st.stop()

players = numeric_columns(raw_players)
placements = placements.copy()
placements["year"] = pd.to_numeric(placements["year"], errors="coerce")
placements["final_placement"] = pd.to_numeric(
    placements["final_placement"], errors="coerce"
)

# The dashboard focuses on international top-eight teams in each event.
top8_data = top8_players(players, placements)
if top8_data.empty:
    st.error(
        "No player records matched the international top-eight placement table. "
        "Check that event names and team names match between the two tables."
    )
    st.stop()

agent_art, map_art = load_artwork()
agent_details = load_agent_details()
map_minimaps = load_map_minimaps()


# ============================================================
# SIDEBAR / GLOBAL FILTERS
# ============================================================

st.sidebar.markdown("## 🎯 VALORANT META")
st.sidebar.caption("PRO SCENE • HISTORICAL ANALYTICS • 2021–2026")
st.sidebar.divider()
st.sidebar.markdown("### GLOBAL FILTERS")

available_years = sorted(top8_data["year"].dropna().astype(int).unique().tolist())
selected_years = st.sidebar.multiselect(
    "Tournament year",
    available_years,
    default=available_years,
)

filtered = top8_data[top8_data["year"].isin(selected_years)].copy()

available_events = sorted(filtered["event_name"].dropna().unique().tolist())
selected_events = st.sidebar.multiselect(
    "Tournament",
    available_events,
    default=available_events,
)
filtered = filtered[filtered["event_name"].isin(selected_events)].copy()

available_maps = sorted(filtered["map_name"].dropna().unique().tolist())
selected_maps = st.sidebar.multiselect(
    "Map",
    available_maps,
    default=available_maps,
)
filtered = filtered[filtered["map_name"].isin(selected_maps)].copy()

st.sidebar.divider()
st.sidebar.caption(f"Player-map rows in view: {len(filtered):,}")
st.sidebar.caption("Filters apply across all analytics pages.")
st.sidebar.caption("Dataset: international event top eight, not yearly top eight.")


# ============================================================
# HEADER
# ============================================================

st.markdown(
    """
    <div class="hero">
        <div class="eyebrow">PRO META INTELLIGENCE • INTERNATIONAL EVENTS</div>
        <div class="hero-title">VALORANT META TRACKER</div>
        <div class="hero-sub">
            Explore the competitive landscape through players, agents, teams,
            compositions, and maps across the 2021–2026 international VCT era.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# TOP NAVIGATION
# ============================================================

page_labels = {
    "🏠  Overview": "Overview",
    "👤  Players": "Players",
    "🎭  Agents": "Agents",
    "🏆  Teams": "Teams",
    "🧩  Compositions": "Compositions",
    "🗺️  Maps": "Maps",
    "🧭  Planner": "Planner",
    "📚  Data & Guide": "Data & Guide",
}
st.markdown(
    """
    <style>
    div[data-testid="stRadio"] > div {
        display: flex; flex-wrap: nowrap; gap: .45rem;
        width: 100%; overflow-x: auto; white-space: nowrap;
        padding: .55rem; background: #10151e;
        border: 1px solid #283140; border-radius: 12px;
    }
    div[data-testid="stRadio"] > div > label {
        flex: 0 0 auto;
    }
    div[data-testid="stRadio"] label {
        background: #171e29; border: 1px solid #303b4c;
        border-radius: 8px; padding: .45rem .8rem;
        margin: 0; transition: all .15s ease;
    }
    div[data-testid="stRadio"] label:hover {
        border-color: #ff4655; background: #25202a;
    }
    div[data-testid="stRadio"] label p { font-weight: 650; }
    </style>
    """,
    unsafe_allow_html=True,
)
selected_page_label = st.radio(
    "Main navigation",
    list(page_labels.keys()),
    horizontal=True,
    label_visibility="collapsed",
)
page = page_labels[selected_page_label]
st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)


# ============================================================
# OVERVIEW
# ============================================================

if page == "Overview":
    heading(
        "COMMAND CENTER",
        "Competitive overview",
        "A snapshot of the international top-eight dataset under the selected filters.",
    )

    st.markdown(
        """
        <div class="hero" style="margin-top:0">
          <div class="eyebrow">YOUR COMPETITIVE RESEARCH COMPANION</div>
          <div class="hero-title" style="font-size:2.15rem">Understand the meta. Find the patterns.</div>
          <div class="hero-sub">
            This tracker turns historical international VALORANT tournament data into an
            interactive scouting and research workspace. Compare how pros perform,
            which agents appear on which maps, what team compositions are used, and how
            competitive trends shift from year to year.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    intro_cols = st.columns(3)
    intro_cards = [
        ("🎭", "Scout agents", "Review official roles and abilities alongside historical performance, map results, and observed pairings."),
        ("🧠", "Read the meta", "Track agent popularity, player performance, team placements, and five-agent compositions."),
        ("🧭", "Explore the evidence", "Use the year, tournament, and map filters to focus the same dataset across every section."),
    ]
    for col, (symbol, title, description) in zip(intro_cols, intro_cards):
        with col:
            st.markdown(f"""<div style="background:#141a24;border:1px solid #283140;border-radius:12px;padding:16px;min-height:145px"><div style="font-size:1.5rem">{symbol}</div><b>{title}</b><div style="color:#aab3c1;font-size:.85rem;margin-top:7px">{description}</div></div>""", unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("PLAYER-MAP RECORDS", f"{len(filtered):,}")
    c2.metric("PLAYED MAPS", f"{unique_count(filtered, 'map_record_id'):,}")
    c3.metric("PLAYERS", f"{unique_count(filtered, 'player_name'):,}")
    c4.metric("AGENT PICKS", f"{filtered['agent'].notna().sum():,}")

    left, right = st.columns([1.15, 1])
    with left:
        heading("AGENT META", "Most-played agents")
        agent_counts = (
            filtered["agent"].dropna().value_counts().head(10)
            .rename_axis("Agent").reset_index(name="Picks")
        )
        if not agent_counts.empty:
            fig = px.bar(
                agent_counts.sort_values("Picks"),
                x="Picks", y="Agent", orientation="h", text="Picks",
                color="Picks", color_continuous_scale=["#69232d", RED],
            )
            fig.update_layout(coloraxis_showscale=False)
            st.plotly_chart(chart_style(fig, 380), use_container_width=True)

    with right:
        heading("PERFORMANCE", "Average ACS by year")
        trend = filtered.groupby("year", as_index=False)["acs"].mean()
        if not trend.empty:
            fig = px.line(trend, x="year", y="acs", markers=True)
            fig.update_traces(line=dict(color=RED, width=3), marker=dict(size=9))
            st.plotly_chart(chart_style(fig, 380), use_container_width=True)

    heading("SCOUTING BOARD", "Quick leaders")
    left, right = st.columns(2)

    with left:
        st.markdown("**Top ACS performers · minimum 20 maps**")
        leaderboard = player_map_counts(
            filtered.dropna(subset=["player_name", "team_name"]),
            ["player_name", "team_name"],
        )
        leaderboard = leaderboard[leaderboard["Maps"] >= 20]
        leaderboard = leaderboard.sort_values("ACS", ascending=False).head(8)
        if not leaderboard.empty:
            st.dataframe(
                leaderboard[["player_name", "team_name", "Maps", "ACS", "ADR", "KAST"]].round(1),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No players meet the 20-map minimum under the current filters.")

    with right:
        st.markdown("**Most represented teams**")
        team_counts = (
            filtered.groupby("team_name")["map_record_id"].nunique()
            .sort_values(ascending=False).head(8)
            .rename("Played maps").reset_index()
        )
        st.dataframe(team_counts, use_container_width=True, hide_index=True)

    st.caption(
        "Win rates and performance summaries are descriptive. They do not establish "
        "that an agent, composition, or player caused a match result."
    )


# ============================================================
# PLAYERS
# ============================================================

elif page == "Players":
    heading(
        "PLAYER SCOUTING",
        "Player leaderboard",
        "Rank player-team stints by their average performance in the selected sample.",
    )

    metric_options = [
        column for column in ["acs", "adr", "kast", "headshot_pct", "kills", "deaths", "assists"]
        if column in filtered.columns
    ]
    metric_labels = {
        "acs": "Average Combat Score",
        "adr": "Average Damage per Round",
        "kast": "KAST",
        "headshot_pct": "Headshot %",
        "kills": "Kills per map",
        "deaths": "Deaths per map",
        "assists": "Assists per map",
    }

    if not metric_options:
        st.warning("No player performance metrics are available.")
    else:
        chosen_metric = st.selectbox(
            "Rank players by",
            metric_options,
            index=metric_options.index("acs") if "acs" in metric_options else 0,
            format_func=lambda value: metric_labels.get(value, value.upper()),
        )
        minimum_maps = st.slider("Minimum maps played", 1, 100, 10)

        board = player_map_counts(
            filtered.dropna(subset=["player_name", "team_name"]),
            ["player_name", "team_name"],
        )
        metric_column = {
            "acs": "ACS", "adr": "ADR", "kast": "KAST",
            "headshot_pct": "HS", "kills": "Kills",
            "deaths": "Deaths", "assists": "Assists",
        }[chosen_metric]
        board = board[board["Maps"] >= minimum_maps].sort_values(
            metric_column, ascending=(chosen_metric == "deaths")
        )
        st.dataframe(
            board[["player_name", "team_name", "Maps", metric_column]]
            .rename(columns={"player_name": "Player", "team_name": "Team"})
            .round(2),
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        heading("PLAYER PROFILE", "Inspect a player")

        player_options = sorted(filtered["player_name"].dropna().astype(str).unique())
        if player_options:
            selected_player = st.selectbox("Choose player", player_options)
            profile = filtered[filtered["player_name"].astype(str) == selected_player].copy()

            team_options = sorted(profile["team_name"].dropna().astype(str).unique())
            if len(team_options) > 1:
                selected_team = st.selectbox("Team stint", team_options)
                profile = profile[profile["team_name"].astype(str) == selected_team]

            profile_maps = profile["map_record_id"].nunique()
            acs = safe_mean(profile["acs"])
            adr = safe_mean(profile["adr"])
            kast = safe_mean(profile["kast"])
            hs = safe_mean(profile["headshot_pct"])

            a, b, c, d = st.columns(4)
            a.metric("MAPS", f"{profile_maps:,}")
            b.metric("AVG ACS", fmt(acs))
            c.metric("AVG ADR", fmt(adr))
            d.metric("AVG KAST", fmt(kast, 1, "%"))

            left, right = st.columns(2)
            with left:
                event_history = (
                    profile.groupby(["year", "event_name"], as_index=False)["acs"]
                    .mean().sort_values(["year", "event_name"])
                )
                if not event_history.empty:
                    fig = px.bar(
                        event_history, x="event_name", y="acs", color="year",
                        title="ACS by tournament",
                    )
                    fig.update_layout(xaxis_tickangle=-35)
                    st.plotly_chart(chart_style(fig, 360), use_container_width=True)
            with right:
                agent_history = (
                    profile.groupby("agent", as_index=False)
                    .agg(Picks=("map_record_id", "nunique"), ACS=("acs", "mean"))
                    .sort_values("Picks", ascending=False)
                )
                if not agent_history.empty:
                    fig = px.bar(
                        agent_history.sort_values("Picks"),
                        x="Picks", y="agent", orientation="h",
                        title="Agent usage in selected player sample",
                    )
                    fig.update_traces(marker_color=RED)
                    st.plotly_chart(chart_style(fig, 360), use_container_width=True)

            st.markdown("**Additional performance metrics**")
            d1, d2, d3, d4 = st.columns(4)
            d1.metric("HEADSHOT %", fmt(hs, 1, "%"))
            d2.metric("AVG KILLS", fmt(safe_mean(profile["kills"])))
            d3.metric("AVG DEATHS", fmt(safe_mean(profile["deaths"])))
            d4.metric("AVG ASSISTS", fmt(safe_mean(profile["assists"])))
            st.caption(
                "Player records are grouped by player name and team name. "
                "No unverified player identity merging or portrait matching is applied."
            )


# ============================================================
# AGENTS
# ============================================================

elif page == "Agents":
    heading(
        "AGENT INTELLIGENCE",
        "Agent dossiers",
        "Explore each agent's role, official ability kit, competitive strengths, weaknesses, map results, and statistical pairings.",
    )

    agent_stats = (
        filtered.dropna(subset=["agent"])
        .groupby("agent")
        .agg(
            Picks=("stat_id", "count"),
            Maps=("map_record_id", "nunique"),
            ACS=("acs", "mean"),
            ADR=("adr", "mean"),
            KAST=("kast", "mean"),
            Map_Win_Rate=("won_map", "mean"),
        )
        .reset_index()
        .sort_values("Picks", ascending=False)
    )
    agent_stats["Map_Win_Rate"] *= 100

    if not agent_stats.empty:
        # Agent selection is data-driven and respects all global filters.
        selected_agent = st.selectbox(
            "Choose an agent",
            agent_stats["agent"].tolist(),
            format_func=lambda name: f"{name}  ·  {int(agent_stats.loc[agent_stats['agent'] == name, 'Picks'].iloc[0]):,} picks",
        )
        profile = filtered[filtered["agent"] == selected_agent].copy()
        meta = agent_details.get(str(selected_agent).casefold(), {})
        art_url = agent_art.get(str(selected_agent).casefold())

        hero_left, hero_right = st.columns([1, 2.4], vertical_alignment="center")
        with hero_left:
            if art_url:
                st.image(art_url, use_container_width=True)
        with hero_right:
            st.markdown(f"## {selected_agent}")
            st.markdown(f"**{meta.get('role', 'Role details unavailable')}**")
            st.write(meta.get("description") or "Official agent description is currently unavailable.")
            st.caption("Agent artwork, role, and ability descriptions are retrieved from the community-maintained VALORANT API. Competitive metrics below come from this project's filtered historical dataset.")

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("PICKS", f"{len(profile):,}")
        k2.metric("MAPS PLAYED", f"{profile['map_record_id'].nunique():,}")
        k3.metric("AVG ACS", fmt(safe_mean(profile["acs"])))
        k4.metric("OBSERVED MAP WIN RATE", fmt(safe_mean(profile["won_map"]) * 100 if profile["won_map"].notna().any() else None, 1, "%"))

        tab_profile, tab_maps, tab_pairs = st.tabs(
            ["📊 Performance profile", "🗺️ Recommended maps", "🤝 Agent pairings"]
        )

        with tab_profile:
            st.markdown("### Ability kit")
            abilities = meta.get("abilities", [])
            if abilities:
                ability_cols = st.columns(min(4, len(abilities)))
                for idx, ability in enumerate(abilities):
                    with ability_cols[idx % len(ability_cols)]:
                        st.markdown(f"**{ability.get('name', 'Ability')}**")
                        st.markdown(
                            format_ability_description(ability.get("description") or ""),
                            unsafe_allow_html=True,
                        )
            else:
                st.info("Ability information could not be loaded. Competitive statistics remain available.")

            st.markdown("### Competitive strengths & weaknesses")
            # Relative performance indicators, not claims about the agent's in-game kit.
            metric_specs = [
                ("ACS", "acs", "higher"),
                ("ADR", "adr", "higher"),
                ("KAST", "kast", "higher"),
                ("Headshot %", "headshot_pct", "higher"),
            ]
            strengths, weaknesses = [], []
            for label, column, direction in metric_specs:
                agent_value = safe_mean(profile[column]) if column in profile else None
                baseline = safe_mean(filtered[column]) if column in filtered else None
                if agent_value is None or baseline is None:
                    continue
                if agent_value >= baseline * 1.03:
                    strengths.append((label, agent_value, baseline))
                elif agent_value <= baseline * 0.97:
                    weaknesses.append((label, agent_value, baseline))
            left, right = st.columns(2)
            with left:
                st.markdown("#### <span style='color:#55c98a'>▲ Relative strengths</span>", unsafe_allow_html=True)
                if strengths:
                    for label, value, baseline in strengths:
                        st.markdown(f"**{label}:** {fmt(value)} vs dataset average {fmt(baseline)}")
                else:
                    st.caption("No measured metric is at least 3% above the filtered dataset average.")
            with right:
                st.markdown("#### <span style='color:#ff7883'>▼ Relative weaknesses</span>", unsafe_allow_html=True)
                if weaknesses:
                    for label, value, baseline in weaknesses:
                        st.markdown(f"**{label}:** {fmt(value)} vs dataset average {fmt(baseline)}")
                else:
                    st.caption("No measured metric is at least 3% below the filtered dataset average.")
            st.caption("Strengths and weaknesses are statistical comparisons of player-map outcomes while using this agent. They are not a judgement of the agent's ability design or proof that the agent caused those outcomes.")

            metric_trend = profile.groupby("year", as_index=False).agg(
                ACS=("acs", "mean"), ADR=("adr", "mean"), KAST=("kast", "mean")
            )
            if not metric_trend.empty:
                fig = px.line(metric_trend, x="year", y=["ACS", "ADR", "KAST"], markers=True, title="Performance trend by year")
                st.plotly_chart(chart_style(fig, 350), use_container_width=True)

        with tab_maps:
            st.markdown("### Maps where this agent has performed best")
            map_profile = (
                profile.groupby("map_name")
                .agg(
                    Maps=("map_record_id", "nunique"),
                    Picks=("stat_id", "count"),
                    ACS=("acs", "mean"),
                    ADR=("adr", "mean"),
                    KAST=("kast", "mean"),
                    Win_Rate=("won_map", "mean"),
                )
                .reset_index()
            )
            map_profile["Win_Rate"] *= 100
            min_map_sample = st.slider("Minimum player-map records per map", 5, 50, 10, key="agent_map_min")
            eligible_maps = map_profile[map_profile["Picks"] >= min_map_sample].copy()
            eligible_maps = eligible_maps.sort_values(["Win_Rate", "Picks"], ascending=[False, False])
            if not eligible_maps.empty:
                best_map = eligible_maps.iloc[0]
                st.success(f"Top observed map: {best_map['map_name']} · {best_map['Win_Rate']:.1f}% map win rate across {int(best_map['Picks'])} player-map records")
                fig = px.bar(eligible_maps.sort_values("Win_Rate"), x="Win_Rate", y="map_name", orientation="h", color="Win_Rate", color_continuous_scale=["#69232d", RED], hover_data=["Maps", "Picks", "ACS"])
                fig.update_layout(coloraxis_showscale=False, xaxis_title="Observed map win rate (%)", yaxis_title="")
                st.plotly_chart(chart_style(fig, 380), use_container_width=True)
                st.dataframe(eligible_maps.rename(columns={"map_name": "Map", "Win_Rate": "Observed map win rate"}).round(1), use_container_width=True, hide_index=True)
            else:
                st.info("Not enough observations per map at the selected minimum.")
            st.caption("Map recommendations are ranked by observed map win rate among maps meeting the sample threshold. They are descriptive, not causal, and may reflect team, opponent, and tournament differences.")

        with tab_pairs:
            st.markdown("### Best statistical agent pairings")
            # Count co-occurrence within the same team's five-player map lineup.
            lineup = (
                filtered.dropna(subset=["agent", "team_name", "map_record_id"])
                .groupby(["team_name", "map_record_id"])
                .agg(Agents=("agent", lambda values: sorted(set(values.astype(str)))),
                     Won=("won_map", "mean"))
                .reset_index()
            )
            pair_rows = []
            for row in lineup.itertuples(index=False):
                if selected_agent not in row.Agents:
                    continue
                for partner in row.Agents:
                    if partner != selected_agent:
                        pair_rows.append({"Partner": partner, "Won": row.Won, "Map": row.map_record_id})
            if pair_rows:
                pair_data = pd.DataFrame(pair_rows)
                pair_summary = pair_data.groupby("Partner").agg(
                    Maps=("Map", "nunique"),
                    Lineup_Records=("Map", "size"),
                    Win_Rate=("Won", "mean"),
                ).reset_index()
                pair_summary["Win_Rate"] *= 100
                min_pair_maps = st.slider("Minimum maps together", 1, 30, 5, key="agent_pair_min")
                pair_summary = pair_summary[pair_summary["Maps"] >= min_pair_maps].sort_values(["Win_Rate", "Maps"], ascending=[False, False])
                if not pair_summary.empty:
                    best = pair_summary.iloc[0]
                    st.success(f"Top observed pairing: {selected_agent} + {best['Partner']} · {best['Win_Rate']:.1f}% across {int(best['Maps'])} maps")
                    fig = px.bar(pair_summary.sort_values("Win_Rate"), x="Win_Rate", y="Partner", orientation="h", color="Win_Rate", color_continuous_scale=["#69232d", RED], hover_data=["Maps"])
                    fig.update_layout(coloraxis_showscale=False, xaxis_title="Observed team-map win rate (%)", yaxis_title="")
                    st.plotly_chart(chart_style(fig, 380), use_container_width=True)
                    st.dataframe(pair_summary.rename(columns={"Win_Rate": "Observed win rate", "Maps": "Maps together"}).round(1), use_container_width=True, hide_index=True)
                else:
                    st.info("No agent pair meets the selected minimum map sample.")
            else:
                st.info("No complete agent pairing observations are available in this filtered sample.")
            st.caption("Pairings are co-occurrences in the same team's map lineup. Each pair's win rate is descriptive and does not establish synergy or causation; opponent strength and team context are not controlled.")

        with st.expander("All agents in the filtered sample"):
            st.dataframe(agent_stats.rename(columns={"agent": "Agent", "Map_Win_Rate": "Observed map win rate"}).round(1), use_container_width=True, hide_index=True)
    else:
        st.info("No agent records match the current filters.")


# ============================================================
# TEAMS
# ============================================================

elif page == "Teams":
    heading(
        "TEAM INTELLIGENCE",
        "International tournament results",
        "Team appearances and placements across each event's seeded top eight.",
    )

    team_data = placements[
        placements["qualification_scope"].astype(str).eq("international_top_8")
    ].copy()
    team_data = team_data[team_data["year"].isin(selected_years)]
    team_data = team_data[team_data["event_name"].isin(selected_events)]

    if team_data.empty:
        st.info("No team placement records match the selected filters.")
    else:
        summary = (
            team_data.groupby("team_name")
            .agg(
                Appearances=("final_placement", "count"),
                Titles=("final_placement", lambda values: int((values == 1).sum())),
                Runner_ups=("final_placement", lambda values: int((values == 2).sum())),
                Podiums=("final_placement", lambda values: int((values <= 3).sum())),
                Best=("final_placement", "min"),
                Average_Placement=("final_placement", "mean"),
            )
            .reset_index()
            .sort_values(
                ["Titles", "Podiums", "Average_Placement"],
                ascending=[False, False, True],
            )
        )
        summary["Average_Placement"] = summary["Average_Placement"].round(2)

        a, b, c, d = st.columns(4)
        a.metric("TEAM APPEARANCES", f"{len(team_data):,}")
        b.metric("DISTINCT TEAMS", f"{team_data['team_name'].nunique():,}")
        c.metric("TOURNAMENT TITLES", f"{int((team_data['final_placement'] == 1).sum()):,}")
        d.metric("PODIUM FINISHES", f"{int((team_data['final_placement'] <= 3).sum()):,}")

        st.dataframe(
            summary.rename(columns={"team_name": "Team"}),
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        heading("TEAM HISTORY", "Inspect a team's tournament history")
        team_options = sorted(team_data["team_name"].dropna().unique().tolist())
        selected_team = st.selectbox("Choose team", team_options)
        history = team_data[team_data["team_name"] == selected_team].sort_values(
            ["year", "event_name"]
        )
        st.dataframe(
            history[["year", "event_name", "final_placement"]].rename(
                columns={
                    "year": "Year",
                    "event_name": "Tournament",
                    "final_placement": "Final placement",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        team_maps = filtered[filtered["team_name"] == selected_team]
        if not team_maps.empty:
            st.markdown("**Performance in the selected player-map sample**")
            x, y, z = st.columns(3)
            x.metric("PLAYER-MAP RECORDS", f"{len(team_maps):,}")
            y.metric("MAPS", f"{team_maps['map_record_id'].nunique():,}")
            z.metric("AVG ACS", fmt(safe_mean(team_maps["acs"])))
        st.caption(
            "Historical team names are preserved as recorded. Organization aliases "
            "are not merged unless an audited identity mapping is added."
        )


# ============================================================
# COMPOSITIONS
# ============================================================

elif page == "Compositions":
    heading(
        "TACTICAL INTELLIGENCE",
        "Five-agent compositions",
        "Compositions are reconstructed from the five player records on each team-map.",
    )

    if filtered.empty:
        st.info("No player-map records match the current filters.")
    else:
        lineup_rows = []
        group_keys = [
            "year", "event_name", "team_name", "map_record_id", "map_name"
        ]
        for key, group in filtered.groupby(group_keys, dropna=False):
            # A valid team-map lineup must contain five player records and five distinct agents.
            agents = sorted(group["agent"].dropna().astype(str).unique().tolist())
            if len(group) != 5 or len(agents) != 5:
                continue

            row = dict(zip(group_keys, key if isinstance(key, tuple) else (key,)))
            row["Composition"] = " / ".join(agents)
            row["Won"] = group["won_map"].dropna().iloc[0] if group["won_map"].notna().any() else pd.NA
            row["Team ACS"] = safe_mean(group["acs"])
            row["Team ADR"] = safe_mean(group["adr"])
            lineup_rows.append(row)

        composition_data = pd.DataFrame(lineup_rows)
        if composition_data.empty:
            st.warning("No complete five-player team-map lineups were reconstructed.")
        else:
            minimum = st.slider("Minimum maps with composition", 1, 100, 5)
            summary = (
                composition_data.groupby("Composition")
                .agg(
                    Maps=("Composition", "size"),
                    Map_Win_Rate=("Won", "mean"),
                    Average_Team_ACS=("Team ACS", "mean"),
                    Average_Team_ADR=("Team ADR", "mean"),
                )
                .reset_index()
            )
            summary = summary[summary["Maps"] >= minimum].copy()
            summary["Map_Win_Rate"] *= 100
            summary = summary.sort_values(
                ["Map_Win_Rate", "Maps"], ascending=[False, False]
            )

            st.dataframe(
                summary.round(1),
                use_container_width=True,
                hide_index=True,
            )

            if not summary.empty:
                fig = px.scatter(
                    summary,
                    x="Maps",
                    y="Map_Win_Rate",
                    size="Maps",
                    color="Average_Team_ACS",
                    hover_name="Composition",
                    color_continuous_scale=["#69232d", RED],
                    labels={
                        "Map_Win_Rate": "Map win rate (%)",
                        "Average_Team_ACS": "Average team ACS",
                    },
                )
                st.plotly_chart(chart_style(fig, 420), use_container_width=True)

            st.caption(
                "A composition's win rate is calculated at the team-map level. "
                "It is descriptive, not evidence that the lineup caused the result. "
                "Small samples can produce extreme percentages."
            )


# ============================================================
# MAPS
# ============================================================

elif page == "Maps":
    heading(
        "MAP INTELLIGENCE",
        "Map pool",
        "Explore played-map frequency, average performance, and agent selection.",
    )

    map_stats = (
        filtered.groupby("map_name")
        .agg(
            Played_Maps=("map_record_id", "nunique"),
            Player_Map_Rows=("stat_id", "count"),
            Average_ACS=("acs", "mean"),
        )
        .reset_index()
        .sort_values("Played_Maps", ascending=False)
    )

    if map_stats.empty:
        st.info("No map data matches the current filters.")
    else:
        map_columns = st.columns(4)
        for index, row in enumerate(map_stats.itertuples(index=False)):
            with map_columns[index % 4]:
                image_url = map_art.get(str(row.map_name).casefold())
                if image_url:
                    st.image(image_url, use_container_width=True)
                st.markdown(f"**{row.map_name}**")
                st.caption(f"{int(row.Played_Maps)} played maps")

        st.divider()
        st.dataframe(
            map_stats.rename(
                columns={
                    "map_name": "Map",
                    "Played_Maps": "Played maps",
                    "Player_Map_Rows": "Player-map records",
                    "Average_ACS": "Average ACS",
                }
            ).round(1),
            use_container_width=True,
            hide_index=True,
        )

        selected_map = st.selectbox("Inspect map", map_stats["map_name"].tolist())
        map_data = filtered[filtered["map_name"] == selected_map]

        a, b, c = st.columns(3)
        a.metric("PLAYED MAPS", f"{map_data['map_record_id'].nunique():,}")
        b.metric("AVG ACS", fmt(safe_mean(map_data["acs"])))
        c.metric("AGENTS PICKED", f"{map_data['agent'].nunique():,}")

        agent_usage = (
            map_data["agent"].dropna().value_counts().head(12)
            .rename_axis("Agent").reset_index(name="Picks")
        )
        if not agent_usage.empty:
            fig = px.bar(
                agent_usage.sort_values("Picks"),
                x="Picks", y="Agent", orientation="h",
            )
            fig.update_traces(marker_color=RED)
            st.plotly_chart(chart_style(fig, 390), use_container_width=True)


# ============================================================
# DATA & GUIDE
# ============================================================



# ============================================================
# STRATEGY PLANNER
# ============================================================

elif page == "Planner":
    heading(
        "TACTICAL WORKSPACE",
        "Strategy planner",
        "Build executes, defensive setups, utility lineups and rotations on an interactive map.",
    )

    st.markdown(
        """
        <div class="hero" style="margin-top:0">
          <div class="eyebrow">PLAN THE EXECUTE • CONTROL THE SPACE</div>
          <div class="hero-title" style="font-size:2.05rem">
            Your team's tactical whiteboard.
          </div>
          <div class="hero-sub">
            Place agent portraits, visualize team vision, mark walls,
            animate utility, and draw plans directly on the minimap.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # --------------------------------------------------------
    # MAP SELECTION
    # --------------------------------------------------------

    planner_maps = sorted(
        top8_data["map_name"]
        .dropna()
        .astype(str)
        .str.strip()
        .unique()
        .tolist(),
        key=str.casefold,
    )

    if not planner_maps:
        planner_maps = sorted(
            {name.title() for name in map_minimaps.keys()},
            key=str.casefold,
        )

    if planner_maps:
        top_map = (
            "Ascent"
            if "Ascent" in planner_maps
            else planner_maps[0]
        )

        chosen_map = st.selectbox(
            "🗺️ Choose tactical map",
            planner_maps,
            index=planner_maps.index(top_map),
            key="planner_map_select",
        )
    else:
        chosen_map = "Map unavailable"
        st.warning("No map names were found in the historical database.")

    # --------------------------------------------------------
    # AGENT SELECTION
    # --------------------------------------------------------

    fallback_agents = [
        "Astra", "Breach", "Brimstone", "Chamber",
        "Clove", "Cypher", "Deadlock", "Fade",
        "Gekko", "Harbor", "Iso", "Jett",
        "KAY/O", "Killjoy", "Neon", "Omen",
        "Phoenix", "Raze", "Reyna", "Sage",
        "Skye", "Sova", "Tejo", "Veto",
        "Viper", "Vyse", "Waylay", "Yoru",
    ]

    database_agents = {
        str(name).strip()
        for name in top8_data["agent"].dropna().tolist()
        if str(name).strip()
    }

    api_agents = {
        name.title() if name.islower() else name
        for name in agent_details.keys()
    }

    agent_options = sorted(
        database_agents | api_agents | set(fallback_agents),
        key=str.casefold,
    )

    # --------------------------------------------------------
    # AGENT ABILITIES
    # --------------------------------------------------------

    agent_abilities = {}
    agent_ability_icons = {}

    fallback_abilities = [
        "Basic Ability 1",
        "Basic Ability 2",
        "Signature Ability",
        "Ultimate Ability",
    ]

    for agent_name in agent_options:
        details = agent_details.get(agent_name.casefold(), {})

        abilities_data = details.get("abilities", [])

        ability_names = [
            item.get("name")
            for item in abilities_data
            if item.get("name")
        ]

        agent_abilities[agent_name] = (
            ability_names if ability_names else fallback_abilities.copy()
        )

        agent_ability_icons[agent_name] = {
            item.get("name"): item.get("icon")
            for item in abilities_data
            if item.get("name")
            and isinstance(item.get("icon"), str)
            and item.get("icon").startswith("http")
        }

    # --------------------------------------------------------
    # MAP IMAGE LOOKUP
    # --------------------------------------------------------

    # Normalize names for matching without changing visible labels.
    map_lookup = {
        str(name).strip().casefold(): url
        for name, url in map_minimaps.items()
    }

    minimap_url = map_lookup.get(chosen_map.casefold(), "")

    st.caption(
        "Use the board toolbar to choose agents, team side, "
        "map perspective, abilities, and drawing tools. "
        "Your setup is saved in this browser for each map."
    )

    if minimap_url:
        st.success(f"Map image found: {chosen_map}")
    else:
        st.warning(
            f"No tactical minimap image was found for {chosen_map}. "
            "The board will use its grid fallback."
        )

    # --------------------------------------------------------
    # RENDER STRATEGY BOARD
    # --------------------------------------------------------


def render_strategy_board(
    map_name: str,
    map_image: str | None,
    agent_options: list[str],
    agent_abilities: dict[str, list[str]],
    agent_images: dict[str, str] | None = None,
    ability_icons: dict[str, dict[str, str]] | None = None,
):
    import json
    import streamlit.components.v1 as components

    payload = {
        "mapName": map_name,
        "mapImage": map_image or "",
        "agents": agent_options or [],
        "abilities": agent_abilities or {},
        "agentImages": agent_images or {},
        "abilityIcons": ability_icons or {},
    }

    payload_json = json.dumps(payload).replace("</", "<\\/")

    html = r"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; }

        body {
            margin: 0;
            padding: 12px;
            background: #101319;
            color: #f2f2f2;
            font-family: Arial, sans-serif;
        }

        .toolbar {
            display: flex;
            flex-wrap: wrap;
            gap: 9px;
            align-items: end;
            padding: 12px;
            margin-bottom: 12px;
            background: #191e27;
            border: 1px solid #303744;
            border-radius: 10px;
        }

        .control {
            display: flex;
            flex-direction: column;
            gap: 5px;
            flex: 1;
            min-width: 130px;
        }

        label {
            color: #aeb8c7;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }

        select, button {
            width: 100%;
            min-height: 37px;
            padding: 8px;
            color: #f2f2f2;
            background: #252d39;
            border: 1px solid #414c5d;
            border-radius: 6px;
            font-size: 13px;
        }

        button {
            cursor: pointer;
            font-weight: bold;
        }

        button:hover, select:hover {
            border-color: #ff4655;
        }

        button.active {
            background: #ff4655;
            border-color: #ff4655;
            color: white;
        }

        .actions {
            display: flex;
            flex-wrap: wrap;
            gap: 7px;
            width: 100%;
        }

        .actions button {
            flex: 1;
            min-width: 100px;
        }

        .board-info {
            display: flex;
            justify-content: space-between;
            gap: 10px;
            flex-wrap: wrap;
            margin: 8px 2px;
            color: #aeb8c7;
            font-size: 12px;
        }

        .canvas-wrap {
            width: 100%;
            overflow: hidden;
            border: 1px solid #394454;
            border-radius: 9px;
            background: #171d26;
        }

        canvas {
            display: block;
            width: 100%;
            height: auto;
            cursor: crosshair;
            touch-action: none;
        }

        .status {
            margin-top: 9px;
            padding: 9px 11px;
            background: #191e27;
            border: 1px solid #303744;
            border-radius: 7px;
            color: #c5ceda;
            font-size: 12px;
        }

        .hint {
            color: #8995a5;
            font-size: 11px;
            margin-top: 7px;
        }
    </style>
    </head>

    <body>
    <div class="toolbar">

        <div class="control">
            <label>Agent</label>
            <select id="agentSelect"></select>
        </div>

        <div class="control">
            <label>Team side</label>
            <select id="sideSelect">
                <option>Attack</option>
                <option>Defense</option>
            </select>
        </div>

        <div class="control">
            <label>Ability</label>
            <select id="abilitySelect"></select>
        </div>

        <div class="control">
            <label>Board tool</label>
            <select id="toolSelect">
                <option value="agent">Place agent</option>
                <option value="utility">Place ability marker</option>
                <option value="wall">Draw wall</option>
                <option value="erase">Erase marker</option>
            </select>
        </div>

        <div class="actions">
            <button id="placeButton" class="active">Place agent</button>
            <button id="utilityButton">Place utility</button>
            <button id="wallButton">Draw wall</button>
            <button id="eraseButton">Erase</button>
            <button id="undoButton">Undo</button>
            <button id="clearButton">Clear board</button>
        </div>
    </div>

    <div class="board-info">
        <span id="mapLabel">TACTICAL MAP</span>
        <span id="agentCount">Agents placed: 0</span>
    </div>

    <div class="canvas-wrap">
        <canvas id="board" width="1200" height="760"></canvas>
    </div>

    <div class="status" id="status">
        Loading tactical workspace...
    </div>

    <div class="hint">
        Select an agent and click the map to place it. Select utility to mark an ability location.
        Draw walls by clicking two points. Use Undo to remove your last action.
    </div>

    <script>
    const cfg = __PAYLOAD__;

    const canvas = document.getElementById("board");
    const ctx = canvas.getContext("2d");

    const agentSelect = document.getElementById("agentSelect");
    const sideSelect = document.getElementById("sideSelect");
    const abilitySelect = document.getElementById("abilitySelect");
    const toolSelect = document.getElementById("toolSelect");

    const statusBox = document.getElementById("status");
    const mapLabel = document.getElementById("mapLabel");
    const agentCount = document.getElementById("agentCount");

    const mapImg = new Image();
    let mapReady = false;

    let agents = [];
    let utilities = [];
    let walls = [];
    let wallStart = null;

    let activeTool = "agent";

    const colors = {
        Attack: "#ff4655",
        Defense: "#55a8ff"
    };

    mapLabel.textContent = "MAP: " + cfg.mapName.toUpperCase();

    function setStatus(message) {
        statusBox.textContent = message;
    }

    function populateAgents() {
        agentSelect.innerHTML = "";

        const list = cfg.agents.length
            ? cfg.agents
            : ["Jett", "Omen", "Sova", "Killjoy", "Viper"];

        list.forEach(function(name) {
            const option = document.createElement("option");
            option.value = name;
            option.textContent = name;
            agentSelect.appendChild(option);
        });

        updateAbilities();
    }

    function updateAbilities() {
        const agent = agentSelect.value;
        const abilities = cfg.abilities[agent] || [
            "Basic Ability 1",
            "Basic Ability 2",
            "Signature Ability",
            "Ultimate Ability"
        ];

        abilitySelect.innerHTML = "";

        abilities.forEach(function(name) {
            const option = document.createElement("option");
            option.value = name;
            option.textContent = name;
            abilitySelect.appendChild(option);
        });
    }

    function drawGrid() {
        ctx.fillStyle = "#171d26";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.strokeStyle = "rgba(255,255,255,0.055)";
        ctx.lineWidth = 1;

        for (let x = 0; x <= canvas.width; x += 50) {
            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, canvas.height);
            ctx.stroke();
        }

        for (let y = 0; y <= canvas.height; y += 50) {
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(canvas.width, y);
            ctx.stroke();
        }

        ctx.fillStyle = "#657080";
        ctx.font = "bold 17px Arial";
        ctx.textAlign = "center";
        ctx.fillText(cfg.mapName.toUpperCase(), canvas.width / 2, 35);
    }

    function drawMap() {
        drawGrid();

        if (mapReady) {
            ctx.save();
            ctx.globalAlpha = 0.88;
            ctx.drawImage(mapImg, 0, 0, canvas.width, canvas.height);
            ctx.restore();
        }

        drawWalls();
        drawUtilities();
        drawAgents();

        if (wallStart) {
            ctx.beginPath();
            ctx.arc(wallStart.x, wallStart.y, 8, 0, Math.PI * 2);
            ctx.fillStyle = "#ffcf5c";
            ctx.fill();
        }

        agentCount.textContent = "Agents placed: " + agents.length;
    }

    function drawAgents() {
        agents.forEach(function(agent) {
            const color = colors[agent.side] || "#ffffff";
            const imageUrl = cfg.agentImages[agent.name];

            ctx.save();

            ctx.beginPath();
            ctx.arc(agent.x, agent.y, 24, 0, Math.PI * 2);
            ctx.fillStyle = "#111820";
            ctx.fill();
            ctx.lineWidth = 4;
            ctx.strokeStyle = color;
            ctx.stroke();

            if (imageUrl) {
                const img = new Image();
                img.src = imageUrl;

                try {
                    ctx.save();
                    ctx.beginPath();
                    ctx.arc(agent.x, agent.y, 19, 0, Math.PI * 2);
                    ctx.clip();

                    if (img.complete && img.naturalWidth > 0) {
                        ctx.drawImage(img, agent.x - 19, agent.y - 19, 38, 38);
                    } else {
                        drawAgentInitial(agent);
                    }

                    ctx.restore();
                } catch (e) {
                    drawAgentInitial(agent);
                }
            } else {
                drawAgentInitial(agent);
            }

            ctx.fillStyle = "#ffffff";
            ctx.font = "bold 13px Arial";
            ctx.textAlign = "center";
            ctx.fillText(agent.name, agent.x, agent.y + 42);

            ctx.restore();
        });
    }

    function drawAgentInitial(agent) {
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 16px Arial";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(agent.name.substring(0, 2).toUpperCase(), agent.x, agent.y);
    }

    function drawUtilities() {
        utilities.forEach(function(item) {
            ctx.save();

            ctx.beginPath();
            ctx.arc(item.x, item.y, 17, 0, Math.PI * 2);
            ctx.fillStyle = "rgba(255,207,92,0.20)";
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = "#ffcf5c";
            ctx.stroke();

            ctx.fillStyle = "#ffcf5c";
            ctx.font = "bold 11px Arial";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText("U", item.x, item.y);

            ctx.fillStyle = "#ffffff";
            ctx.font = "11px Arial";
            ctx.fillText(item.ability, item.x, item.y + 30);

            ctx.restore();
        });
    }

    function drawWalls() {
        walls.forEach(function(wall) {
            ctx.beginPath();
            ctx.moveTo(wall.a.x, wall.a.y);
            ctx.lineTo(wall.b.x, wall.b.y);
            ctx.strokeStyle = "#ffcf5c";
            ctx.lineWidth = 5;
            ctx.lineCap = "round";
            ctx.stroke();
        });
    }

    function getCanvasPoint(event) {
        const rect = canvas.getBoundingClientRect();

        return {
            x: (event.clientX - rect.left) * canvas.width / rect.width,
            y: (event.clientY - rect.top) * canvas.height / rect.height
        };
    }

    function setTool(tool) {
        activeTool = tool;
        toolSelect.value = tool;

        document.querySelectorAll(".actions button").forEach(function(button) {
            button.classList.remove("active");
        });

        const buttonMap = {
            agent: "placeButton",
            utility: "utilityButton",
            wall: "wallButton",
            erase: "eraseButton"
        };

        document.getElementById(buttonMap[tool]).classList.add("active");

        wallStart = null;

        const labels = {
            agent: "Click the map to place the selected agent.",
            utility: "Click the map to place the selected ability marker.",
            wall: "Click two points on the map to draw a wall.",
            erase: "Click near an agent or utility marker to remove it."
        };

        setStatus(labels[tool]);
        drawMap();
    }

    function removeNearest(point) {
        let nearestAgent = -1;
        let nearestDistance = 34;

        agents.forEach(function(agent, index) {
            const distance = Math.hypot(agent.x - point.x, agent.y - point.y);

            if (distance < nearestDistance) {
                nearestDistance = distance;
                nearestAgent = index;
            }
        });

        if (nearestAgent >= 0) {
            agents.splice(nearestAgent, 1);
            return;
        }

        let nearestUtility = -1;
        let utilityDistance = 25;

        utilities.forEach(function(item, index) {
            const distance = Math.hypot(item.x - point.x, item.y - point.y);

            if (distance < utilityDistance) {
                utilityDistance = distance;
                nearestUtility = index;
            }
        });

        if (nearestUtility >= 0) {
            utilities.splice(nearestUtility, 1);
        }
    }

    canvas.addEventListener("click", function(event) {
        const point = getCanvasPoint(event);

        if (activeTool === "agent") {
            agents.push({
                x: point.x,
                y: point.y,
                name: agentSelect.value,
                side: sideSelect.value
            });

            setStatus(agentSelect.value + " placed on the map.");
        }

        else if (activeTool === "utility") {
            utilities.push({
                x: point.x,
                y: point.y,
                ability: abilitySelect.value,
                agent: agentSelect.value
            });

            setStatus(abilitySelect.value + " marker placed.");
        }

        else if (activeTool === "wall") {
            if (!wallStart) {
                wallStart = point;
                setStatus("First wall point selected. Click a second point.");
            } else {
                walls.push({
                    a: wallStart,
                    b: point
                });

                wallStart = null;
                setStatus("Wall added.");
            }
        }

        else if (activeTool === "erase") {
            removeNearest(point);
            setStatus("Selected marker removed, if one was nearby.");
        }

        drawMap();
    });

    agentSelect.addEventListener("change", updateAbilities);

    toolSelect.addEventListener("change", function() {
        setTool(toolSelect.value);
    });

    document.getElementById("placeButton").addEventListener("click", function() {
        setTool("agent");
    });

    document.getElementById("utilityButton").addEventListener("click", function() {
        setTool("utility");
    });

    document.getElementById("wallButton").addEventListener("click", function() {
        setTool("wall");
    });

    document.getElementById("eraseButton").addEventListener("click", function() {
        setTool("erase");
    });

    document.getElementById("undoButton").addEventListener("click", function() {
        if (wallStart) {
            wallStart = null;
        } else if (walls.length) {
            walls.pop();
        } else if (utilities.length) {
            utilities.pop();
        } else if (agents.length) {
            agents.pop();
        }

        setStatus("Last action undone.");
        drawMap();
    });

    document.getElementById("clearButton").addEventListener("click", function() {
        agents = [];
        utilities = [];
        walls = [];
        wallStart = null;

        setStatus("Board cleared.");
        drawMap();
    });

    populateAgents();
    drawMap();
    setTool("agent");

    if (cfg.mapImage) {
        mapImg.onload = function() {
            mapReady = true;
            drawMap();
            setStatus("Map loaded. Tactical workspace ready.");
        };

        mapImg.onerror = function() {
            setStatus("Map image unavailable. Grid workspace is ready; you can still use all tools.");
        };

        mapImg.src = cfg.mapImage;
    } else {
        setStatus("No map image URL supplied. Grid workspace is ready; you can still use all tools.");
    }
    </script>
    </body>
    </html>
    """

    html = html.replace("__PAYLOAD__", payload_json)

    components.html(
        html,
        height=900,
        scrolling=True,
    )

    )
# ============================================================
# STRATEGY PLANNER
# ============================================================

elif page == "Data & Guide":
    heading(
        "METHODOLOGY",
        "Data & guide",
        "Dataset coverage, definitions, and important interpretation notes.",
    )

    st.markdown("### Dataset coverage")
    a, b, c, d = st.columns(4)
    a.metric("EVENTS", f"{db_counts['events']:,}")
    b.metric("MATCHES", f"{db_counts['matches']:,}")
    c.metric("MAPS", f"{db_counts['maps']:,}")
    d.metric("PLAYER-MAP ROWS", f"{db_counts['player_rows']:,}")

    e, f = st.columns(2)
    e.metric("TEAM PLACEMENTS", f"{db_counts['placements']:,}")
    f.metric("TOP-EIGHT PLAYER-MAP ROWS", f"{len(top8_data):,}")

    st.markdown(
        """
        The tracker covers international VALORANT Champions Tour events from
        2021 through 2026. Team placement analysis uses the top eight teams
        from each event, not a single top-eight ranking for an entire calendar year.
        """
    )

    st.markdown("### Navigation")
    st.markdown(
        """
        - **Overview:** headline metrics, agent usage, ACS trends, and quick leaders.
        - **Players:** performance leaderboards and player-team profiles.
        - **Agents:** agent pick frequency, performance, and yearly trends.
        - **Teams:** event placements, titles, podiums, and team history.
        - **Compositions:** reconstructed five-agent team-map lineups.
        - **Maps:** map frequency and agent usage by map.
        """
    )

    st.markdown("### Metric definitions and caveats")
    st.markdown(
        """
        - A player-map record represents one player's statistics on one played map.
        - KAST and headshot percentage are stored as fractions and converted to percentages for display.
        - Agent and composition win rates describe observed map outcomes; they do not prove causation.
        - Missing source statistics remain missing rather than being imputed.
        - Unplayed maps are not included in player-map performance analysis.
        - Team names and historical aliases are preserved unless a verified identity mapping is introduced.
        - Player portraits are not shown because the dataset does not currently contain a verified player-image mapping.
        """
    )

    st.markdown("### Current filtered sample")
    a, b, c = st.columns(3)
    a.metric("PLAYER-MAP ROWS", f"{len(filtered):,}")
    b.metric("EVENTS", f"{filtered['event_name'].nunique():,}")
    c.metric("PLAYED MAPS", f"{filtered['map_record_id'].nunique():,}")

    missing = (
        filtered.isna().sum().sort_values(ascending=False)
    )
    missing = missing[missing > 0].head(20)
    if not missing.empty:
        st.markdown("### Missing source values in current sample")
        st.dataframe(
            missing.rename("Missing values").rename_axis("Column").reset_index(),
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("Database validation snapshot"):
        st.write(
            "The local database verification reported 18 events, 479 matches, "
            "1,213 maps, 12,130 player-map records, successful collection status "
            "for all 1,213 maps, exactly 10 player records per map, and zero "
            "orphaned player records."
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()
st.caption(
    "VALORANT PRO META TRACKER • Historical competitive analytics • "
    "Not an official Riot Games product."
)
