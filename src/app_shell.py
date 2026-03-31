from __future__ import annotations

import streamlit as st  

STRATEGY_PAGE_PATH = "pages/1_Strategy_Overview.py"
BATTERY_PAGE_PATH = "pages/2_Battery_Economics.py"

_PAGE_CHROME_CSS = """
<style>
[data-testid="stSidebarNav"] {display: none;}
section[data-testid="stSidebar"] > div:first-child {padding-top: 1rem;}
.block-container {padding-top: 2rem; padding-left: 2.5rem; padding-right: 2.5rem; max-width: 1500px;}
div[data-testid="stMetric"] {
    padding: 0.85rem 1rem;
    border: 1px solid rgba(250, 250, 250, 0.08);
    border-radius: 0.75rem;
    background: rgba(255, 255, 255, 0.02);
}
</style>
"""

_SIDEBAR_WIDTH_CSS = """
<style>
section[data-testid="stSidebar"] {width: 360px !important;}
section[data-testid="stSidebar"] > div {width: 360px !important;}
</style>
"""


def apply_page_chrome() -> None:
    st.markdown(_PAGE_CHROME_CSS, unsafe_allow_html=True)


def apply_sidebar_width() -> None:
    st.markdown(_SIDEBAR_WIDTH_CSS, unsafe_allow_html=True)
