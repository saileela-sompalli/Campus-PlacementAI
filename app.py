"""Campus Placement AI Streamlit application entry point."""
from __future__ import annotations

import streamlit as st
from pathlib import Path

from src.config import load_local_env
from src.logging_config import configure_logging
from src.views import PAGE_ITEMS, PAGE_FUNCTIONS
from src.landing import render_landing_page

load_local_env()
configure_logging()
ROOT = Path(__file__).resolve().parent
APP_LOGO = ROOT / "assets" / "campusplacementai_logo.svg"
st.set_page_config(page_title="CampusPlacementAI", page_icon=str(APP_LOGO), layout="wide")

st.logo(str(APP_LOGO), size="large")

page_objects = {
    key: st.Page(PAGE_FUNCTIONS[key], title=title, icon=icon, url_path=key)
    for title, key, icon in PAGE_ITEMS
}
dashboard_page = page_objects["executive_overview"]
welcome_page = st.Page(
    lambda: render_landing_page(dashboard_page),
    title="Welcome",
    icon=":material/waving_hand:",
    url_path="welcome",
)

groups = {
    "CampusPlacementAI": [welcome_page],
    "Analytics": [],
    "Prediction and skills": [],
    "AI and data tools": [],
    "Operations": [],
}
group_for = {
    "Executive Overview": "Analytics", "Dataset Management": "Analytics", "Data Quality": "Analytics",
    "Placement Analytics": "Analytics", "Branch Analytics": "Analytics", "College-Tier Analytics": "Analytics",
    "Student Performance Analytics": "Analytics", "Skill Analytics": "Analytics", "Student Search": "Analytics",
    "Placement Prediction": "Prediction and skills", "Salary Estimation": "Prediction and skills", "Skill Gap Analysis": "Prediction and skills",
    "ML Model Centre": "Prediction and skills", "Dashboard Builder": "AI and data tools", "SQL Lab": "AI and data tools",
    "Hugging Face AI Assistant": "AI and data tools", "Agentic AI Workspace": "AI and data tools",
    "Agent Execution History": "AI and data tools", "Reports and Exports": "Operations", "System Health and Settings": "Operations",
}
for title, key, icon in PAGE_ITEMS:
    groups[group_for[title]].append(page_objects[key])

navigation = st.navigation(groups, position="sidebar", expanded=True)
if st.sidebar.button("Refresh data", icon=":material/refresh:", width="stretch"):
    st.cache_data.clear()
    st.rerun()
navigation.run()
