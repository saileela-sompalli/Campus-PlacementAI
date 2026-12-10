"""AppTest harness for exercising callable multipage views in isolation."""
import streamlit as st
from src.views import PAGE_FUNCTIONS

selected = st.session_state.get("view_to_test", "executive_overview")
PAGE_FUNCTIONS[selected]()
