from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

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
