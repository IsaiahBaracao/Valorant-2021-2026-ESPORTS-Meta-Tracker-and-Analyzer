from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components

import sys
from pathlib import Path
import json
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
                          agent_abilities: dict[str, list[str]]):
    """Interactive tactical board. LOS checks use user-drawn 2D blockers."""
    payload = {
        "mapName": map_name,
        "mapImage": map_image or "",
        "agentOptions": agent_options,
        "agentAbilities": agent_abilities,
        "agentName": agent_options[0] if agent_options else "Agent",
        "agentSide": "Attack",
        "abilityName": (agent_abilities.get(agent_options[0], ["Utility marker"])[0]
                        if agent_options else "Utility marker"),
    }
    payload_json = json.dumps(payload).replace("</", "<\\/")
    html = r"""<!doctype html>
<html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;background:#0b0e14;color:#edf1f7;font:13px Inter,Arial,sans-serif}
.shell{border:1px solid #303a49;border-radius:13px;overflow:hidden;background:#10151e}
.toolbar{display:flex;flex-wrap:wrap;gap:7px;padding:11px;background:#141a24;border-bottom:1px solid #303a49;align-items:center}
.tool{border:1px solid #3a4658;background:#1a2230;color:#e8edf5;border-radius:7px;padding:8px 11px;cursor:pointer;font-weight:650}
.tool.active{border-color:#ff4655;background:#3a2029;color:#fff}
select{background:#1a2230;color:#edf1f7;border:1px solid #3a4658;border-radius:7px;padding:8px;max-width:180px}
.tool.danger{border-color:#74414a;color:#ff9aa3}
.hint{color:#aab4c2;margin-left:auto;font-size:12px}
.canvas-wrap{padding:10px;background:#0d121a}
canvas{display:block;width:100%;height:auto;max-height:720px;object-fit:contain;background:#111923;border:1px solid #354152;border-radius:8px;touch-action:none}
.legend{display:flex;gap:16px;flex-wrap:wrap;padding:9px 12px;color:#aeb8c7;font-size:12px;border-top:1px solid #303a49}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}
</style></head><body>
<div class="shell">
 <div class="toolbar">
  <button class="tool active" data-tool="select">↖ Select / move</button>
  <button class="tool" data-tool="agent">＋ Place agent</button>
  <button class="tool" data-tool="ability">✦ Place ability</button>
  <button class="tool" data-tool="wall">╱ Draw LOS blocker</button>
  <button class="tool" data-tool="los">⌁ Check line of sight</button>
  <button class="tool danger" id="undo">Undo last</button>
  <button class="tool danger" id="clear">Clear board</button>
  <button class="tool" id="export">↓ Export plan JSON</button>
  <select id="agentSelect" aria-label="Agent"></select>
  <select id="sideSelect" aria-label="Team side"><option>Attack</option><option>Defense</option></select>
  <select id="abilitySelect" aria-label="Ability"></select>
  <span class="hint" id="hint">Select / move: drag markers. Choose a tool to begin.</span>
 </div>
 <div class="canvas-wrap"><canvas id="board" width="1000" height="760"></canvas></div>
 <div class="legend">
  <span><i class="dot" style="background:#ff4655"></i>Attack</span>
  <span><i class="dot" style="background:#55a8ff"></i>Defense</span>
  <span>✦ Ability marker</span><span>— User-drawn LOS blocker</span>
  <span>Green ray = clear · Red ray = blocked</span>
 </div>
</div>
<script>
const cfg=__PAYLOAD__;
const canvas=document.getElementById('board'),ctx=canvas.getContext('2d');
const mapArea={x:20,y:20,w:960,h:720};
const agentSelect=document.getElementById('agentSelect'),sideSelect=document.getElementById('sideSelect'),abilitySelect=document.getElementById('abilitySelect');
(cfg.agentOptions||[]).forEach(n=>{const o=document.createElement('option');o.value=n;o.textContent=n;agentSelect.appendChild(o);});
function refreshAbilityOptions(){const opts=cfg.agentAbilities[cfg.agentName]||['Utility marker'];abilitySelect.innerHTML='';opts.forEach(n=>{const o=document.createElement('option');o.value=n;o.textContent=n;abilitySelect.appendChild(o);});cfg.abilityName=opts[0]||'Utility marker';}
agentSelect.value=cfg.agentName;refreshAbilityOptions();
agentSelect.addEventListener('change',()=>{cfg.agentName=agentSelect.value;refreshAbilityOptions();});
sideSelect.addEventListener('change',()=>{cfg.agentSide=sideSelect.value;});
abilitySelect.addEventListener('change',()=>{cfg.abilityName=abilitySelect.value;});
const storageKey='valorant_strategy_'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'_');
const img=new Image(); let imgReady=false;
if(cfg.mapImage){img.onload=()=>{imgReady=true;draw()};img.onerror=()=>draw();img.src=cfg.mapImage;}
let tool='select',agents=[],abilities=[],walls=[],los=[],pending=null,drag=null,undoStack=[];
function snapshot(){undoStack.push(JSON.stringify({agents,abilities,walls,los}));if(undoStack.length>40)undoStack.shift();}
function restore(s){const d=JSON.parse(s);agents=d.agents;abilities=d.abilities;walls=d.walls;los=d.los;draw();}
function setTool(t){tool=t;pending=null;document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('active',b.dataset.tool===t));
 const tips={select:'Drag placed agents and abilities to reposition them.',agent:'Click the map to place '+cfg.agentName+' ('+cfg.agentSide+').',ability:'Click the map to place '+cfg.abilityName+'.',wall:'Click two points to draw a blocker segment for approximate LOS checks.',los:'Click a placed agent, then click a target point to test line of sight.'};
 document.getElementById('hint').textContent=tips[t]||'';draw();}
document.querySelectorAll('[data-tool]').forEach(b=>b.addEventListener('click',()=>setTool(b.dataset.tool)));
function fitImage(){if(imgReady){let r=Math.min(mapArea.w/img.width,mapArea.h/img.height);let w=img.width*r,h=img.height*r;return{x:mapArea.x+(mapArea.w-w)/2,y:mapArea.y+(mapArea.h-h)/2,w,h};}return mapArea;}
function point(e){let r=canvas.getBoundingClientRect();return{x:(e.clientX-r.left)*canvas.width/r.width,y:(e.clientY-r.top)*canvas.height/r.height};}
function inside(p){let r=fitImage();return p.x>=r.x&&p.x<=r.x+r.w&&p.y>=r.y&&p.y<=r.y+r.h;}
function dist(a,b){return Math.hypot(a.x-b.x,a.y-b.y);}
function hit(p){for(let i=abilities.length-1;i>=0;i--)if(dist(p,abilities[i])<18)return{type:'ability',i};for(let i=agents.length-1;i>=0;i--)if(dist(p,agents[i])<22)return{type:'agent',i};return null;}
function intersect(a,b,c,d){const cross=(p1,p2,p3)=>(p2.x-p1.x)*(p3.y-p1.y)-(p2.y-p1.y)*(p3.x-p1.x);
 const d1=cross(a,b,c),d2=cross(a,b,d),d3=cross(c,d,a),d4=cross(c,d,b);return ((d1>0&&d2<0)||(d1<0&&d2>0))&&((d3>0&&d4<0)||(d3<0&&d4>0));}
function losBlocked(a,b){return walls.some(w=>intersect(a,b,w.a,w.b));}
function draw(){
 ctx.clearRect(0,0,1000,760);ctx.fillStyle='#111923';ctx.fillRect(0,0,1000,760);
 const r=fitImage();if(imgReady)ctx.drawImage(img,r.x,r.y,r.w,r.h);else{
  ctx.fillStyle='#202b39';ctx.fillRect(r.x,r.y,r.w,r.h);ctx.strokeStyle='#39485b';ctx.lineWidth=2;
  for(let x=r.x;x<r.x+r.w;x+=48){ctx.beginPath();ctx.moveTo(x,r.y);ctx.lineTo(x,r.y+r.h);ctx.stroke();}
  for(let y=r.y;y<r.y+r.h;y+=48){ctx.beginPath();ctx.moveTo(r.x,y);ctx.lineTo(r.x+r.w,y);ctx.stroke();}
  ctx.fillStyle='#d5dce7';ctx.font='bold 24px Arial';ctx.textAlign='center';ctx.fillText(cfg.mapName+' · map image unavailable',500,370);
 }
 // blockers
 walls.forEach(w=>{ctx.strokeStyle='#ffca70';ctx.lineWidth=7;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(w.a.x,w.a.y);ctx.lineTo(w.b.x,w.b.y);ctx.stroke();ctx.strokeStyle='#392b1b';ctx.lineWidth=2;ctx.stroke();});
 // LOS rays
 los.forEach(l=>{ctx.strokeStyle=l.blocked?'#ff4655':'#55d69e';ctx.lineWidth=3;ctx.setLineDash([9,6]);ctx.beginPath();ctx.moveTo(l.a.x,l.a.y);ctx.lineTo(l.b.x,l.b.y);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=l.blocked?'#ff7c86':'#69e5ae';ctx.font='bold 14px Arial';ctx.fillText(l.blocked?'BLOCKED':'CLEAR',(l.a.x+l.b.x)/2,(l.a.y+l.b.y)/2-9);});
 // abilities
 abilities.forEach(a=>{ctx.fillStyle=a.side==='Attack'?'#ff4655':'#55a8ff';ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();ctx.arc(a.x,a.y,13,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='#fff';ctx.font='bold 13px Arial';ctx.textAlign='center';ctx.fillText('✦',a.x,a.y+5);ctx.font='11px Arial';ctx.fillText(a.agent+' · '+a.ability,a.x,a.y+29);});
 // agents
 agents.forEach(a=>{ctx.fillStyle=a.side==='Attack'?'#ff4655':'#248bd8';ctx.strokeStyle='#fff';ctx.lineWidth=2.5;ctx.beginPath();ctx.arc(a.x,a.y,17,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.name.slice(0,3).toUpperCase(),a.x,a.y+4);ctx.font='12px Arial';ctx.fillText(a.name+' · '+a.side,a.x,a.y+31);});
 if(pending){ctx.fillStyle='#ffca70';ctx.beginPath();ctx.arc(pending.x,pending.y,5,0,Math.PI*2);ctx.fill();}
 ctx.textAlign='left';
 try{localStorage.setItem(storageKey,JSON.stringify({agents,abilities,walls,los}));}catch(e){}
}
try{const saved=JSON.parse(localStorage.getItem(storageKey)||'null');if(saved){agents=saved.agents||[];abilities=saved.abilities||[];walls=saved.walls||[];los=saved.los||[];}}catch(e){}
canvas.addEventListener('pointerdown',e=>{const p=point(e);if(!inside(p))return;
 if(tool==='select'){let h=hit(p);if(h){drag={...h};snapshot();canvas.setPointerCapture(e.pointerId);}return;}
 if(tool==='agent'){snapshot();agents.push({name:cfg.agentName,side:cfg.agentSide,x:p.x,y:p.y});draw();return;}
 if(tool==='ability'){snapshot();abilities.push({agent:cfg.agentName,ability:cfg.abilityName,side:cfg.agentSide,x:p.x,y:p.y});draw();return;}
 if(tool==='wall'){if(!pending){pending=p;draw();}else{snapshot();walls.push({a:pending,b:p});pending=null;draw();}return;}
 if(tool==='los'){if(!pending){let h=hit(p);if(h&&h.type==='agent'){pending={x:agents[h.i].x,y:agents[h.i].y};document.getElementById('hint').textContent='Now click the target point to test LOS.';}else{document.getElementById('hint').textContent='Select an agent marker first.';}draw();}else{snapshot();let blocked=losBlocked(pending,p);los.push({a:pending,b:p,blocked});pending=null;setTool('los');document.getElementById('hint').textContent=blocked?'BLOCKED: a drawn blocker crosses this ray.':'CLEAR: no drawn blocker crosses this ray.';draw();}return;}
});
canvas.addEventListener('pointermove',e=>{if(!drag)return;const p=point(e);const arr=drag.type==='agent'?agents:abilities;arr[drag.i].x=p.x;arr[drag.i].y=p.y;draw();});
canvas.addEventListener('pointerup',()=>{drag=null;});
document.getElementById('undo').onclick=()=>{if(undoStack.length)restore(undoStack.pop());};
document.getElementById('clear').onclick=()=>{snapshot();agents=[];abilities=[];walls=[];los=[];pending=null;draw();};
document.getElementById('export').onclick=()=>{const data={map:cfg.mapName,exportedAt:new Date().toISOString(),agents,abilities,walls,lineOfSightChecks:los,notice:'LOS checks are approximate 2D checks against user-drawn blockers only; they do not include game collision geometry, elevation, or smoke.'};
 const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='valorant-'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'-strategy.json';a.click();URL.revokeObjectURL(a.href);};
draw();
</script></body></html>"""
    html = html.replace("__PAYLOAD__", payload_json)
    components.html(html, height=850, scrolling=False)


def render_economy_planner(agent_options: list[str]):
    st.markdown("### 💰 Round economy planner")
    st.caption(
        "Build a five-player buy plan. Starting credits, weapon costs, armor, and utility "
        "allowances are editable planning inputs; utility prices vary by agent and purchase."
    )
    presets = {
        "Pistol · 800 credits": (800, "Classic", "Light", 400),
        "Eco · 1,000 credits": (1000, "Sheriff", "None", 200),
        "Half buy · 2,400 credits": (2400, "Spectre", "Light", 400),
        "Full buy · 4,500 credits": (4500, "Vandal", "Heavy", 600),
        "Custom": (4500, "Vandal", "Heavy", 600),
    }
    preset = st.selectbox("Round preset", list(presets), key="planner_econ_preset")
    credits, weapon, shield, utility = presets[preset]
    weapon_costs = {
        "Classic": 0, "Ghost": 500, "Sheriff": 800, "Frenzy": 450,
        "Shorty": 300, "Stinger": 1100, "Spectre": 1600, "Bucky": 850,
        "Judge": 1850, "Bulldog": 2050, "Guardian": 2250, "Phantom": 2900,
        "Vandal": 2900, "Marshal": 950, "Outlaw": 2400, "Operator": 4700,
        "Ares": 1600, "Odin": 3200,
    }
    shield_costs = {"None": 0, "Light": 400, "Heavy": 1000}
    defaults = pd.DataFrame([
        {"Player": f"Player {i+1}", "Agent": "—", "Credits": credits,
         "Weapon": weapon, "Shield": shield, "Utility budget": utility}
        for i in range(5)
    ])
    edited = st.data_editor(
        defaults,
        key=f"planner_economy_{preset}",
        hide_index=True,
        use_container_width=True,
        num_rows="fixed",
        column_config={
            "Player": st.column_config.TextColumn("Player", disabled=True),
            "Agent": st.column_config.SelectboxColumn("Agent", options=["—"] + agent_options),
            "Credits": st.column_config.NumberColumn("Available credits", min_value=0, max_value=10000, step=50),
            "Weapon": st.column_config.SelectboxColumn("Weapon", options=list(weapon_costs)),
            "Shield": st.column_config.SelectboxColumn("Armor", options=list(shield_costs)),
            "Utility budget": st.column_config.NumberColumn("Utility budget", min_value=0, max_value=5000, step=50),
        },
    )
    plan = edited.copy()
    plan["Weapon cost"] = plan["Weapon"].map(weapon_costs).fillna(0)
    plan["Armor cost"] = plan["Shield"].map(shield_costs).fillna(0)
    plan["Total spend"] = plan["Weapon cost"] + plan["Armor cost"] + pd.to_numeric(plan["Utility budget"], errors="coerce").fillna(0)
    plan["Remaining"] = pd.to_numeric(plan["Credits"], errors="coerce").fillna(0) - plan["Total spend"]
    total_credits = int(pd.to_numeric(plan["Credits"], errors="coerce").fillna(0).sum())
    total_spend = int(plan["Total spend"].sum())
    total_remaining = total_credits - total_spend
    c1, c2, c3 = st.columns(3)
    c1.metric("TEAM CREDITS", f"{total_credits:,}")
    c2.metric("TEAM SPEND", f"{total_spend:,}")
    c3.metric("TEAM REMAINING", f"{total_remaining:,}", delta=f"{total_remaining:,} credits")
    display = plan[["Player", "Agent", "Weapon", "Weapon cost", "Shield", "Armor cost", "Utility budget", "Total spend", "Remaining"]]
    st.dataframe(display, hide_index=True, use_container_width=True)
    over = plan[plan["Remaining"] < 0]
    if not over.empty:
        st.error("Over budget: " + ", ".join(over["Player"].astype(str).tolist()))
    else:
        st.success("Every player is within their entered credit budget.")
    st.caption(
        "Preset credits are editable scenario baselines, not a live in-game credit prediction. "
        "Weapon and armor prices are included as planning defaults; verify prices against the current patch."
    )
    csv = plan.to_csv(index=False).encode("utf-8")
    st.download_button("Download economy plan (CSV)", csv, file_name="valorant-economy-plan.csv", mime="text/csv")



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
                        st.caption(ability.get("description") or "Description unavailable.")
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
        "Strategy & economy planner",
        "Build map setups, position agents and utility, test approximate lines of sight, and plan the round buy.",
    )
    st.markdown(
        """
        <div class="hero" style="margin-top:0">
          <div class="eyebrow">PLAN THE EXECUTE • CONTROL THE SPACE • MANAGE THE BUY</div>
          <div class="hero-title" style="font-size:2.05rem">Your team's tactical whiteboard.</div>
          <div class="hero-sub">Choose a map, place your lineup and utility, sketch sight blockers, and export the setup to share with teammates.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    planner_maps = sorted(top8_data["map_name"].dropna().astype(str).unique().tolist())
    if not planner_maps:
        planner_maps = sorted(map_minimaps.keys())
    if planner_maps:
        top_map = "Ascent" if "Ascent" in planner_maps else planner_maps[0]
        chosen_map = st.selectbox(
            "Choose tactical map",
            planner_maps,
            index=planner_maps.index(top_map),
            key="planner_map_select",
        )
    else:
        chosen_map = "Map unavailable"
        st.warning("No map names were found in the historical database.")
    agent_options = sorted(set(top8_data["agent"].dropna().astype(str).tolist()) | {
        name.title() if name.islower() else name for name in agent_details.keys()
    })
    if not agent_options:
        agent_options = ["Jett", "Sova", "Omen", "Killjoy", "Raze"]
    agent_abilities = {}
    for agent_name in agent_options:
        details = agent_details.get(agent_name.casefold(), {})
        names = [item.get("name") for item in details.get("abilities", []) if item.get("name")]
        agent_abilities[agent_name] = names or ["Utility marker"]
    st.caption("Choose the agent, side, and ability directly in the board toolbar. Board edits persist in this browser while you adjust the economy worksheet.")
    minimap_url = map_minimaps.get(chosen_map.casefold())
    if not minimap_url:
        st.warning("The official map radar image could not be loaded. The board will use a grid fallback; check your internet connection.")
    render_strategy_board(chosen_map, minimap_url or "", agent_options, agent_abilities)
    st.info(
        "Line of sight is an approximate 2D planning aid: draw blocker segments yourself, "
        "then test a ray from a placed agent to a target point. It does not know the game's "
        "full collision geometry, elevation, destructible objects, or smoke volumes."
    )
    st.divider()
    render_economy_planner(agent_options)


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
