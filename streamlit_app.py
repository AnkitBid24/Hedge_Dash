import streamlit as st

from src.app_shell import STRATEGY_PAGE_PATH
from src.config import APP_TITLE

st.set_page_config(page_title=APP_TITLE, layout="wide", initial_sidebar_state="expanded")

st.switch_page(STRATEGY_PAGE_PATH)
