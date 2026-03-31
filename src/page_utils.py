from __future__ import annotations

import streamlit as st

from .dashboard import (
    DEFAULT_MARKET_DATA_PATH,
    DEFAULT_REFERENCE_PROFILE_PATH,
    DashboardRun,
    load_market_dataset,
    load_reference_profile_dataset,
    run_dashboard_analysis,
)
from .models.inputs import UserInputs
from .ui import SidebarConfig, render_sidebar


@st.cache_data(show_spinner=False)
def get_market_data():
    return load_market_dataset(DEFAULT_MARKET_DATA_PATH)


@st.cache_data(show_spinner=False)
def get_reference_profiles():
    return load_reference_profile_dataset(DEFAULT_REFERENCE_PROFILE_PATH)


@st.cache_data(show_spinner="Running market scenarios...")
def get_dashboard_run(
    *,
    node: str,
    year: int,
    load_profile_id: str,
    user_inputs: UserInputs,
    risk_volatility_scale: float,
    risk_trials: int,
) -> DashboardRun:
    market_data = get_market_data()
    reference_profiles = get_reference_profiles()
    return run_dashboard_analysis(
        market_df=market_data,
        reference_profiles_df=reference_profiles,
        node=node,
        year=year,
        load_profile_id=load_profile_id,
        user_inputs=user_inputs,
        risk_volatility_scale=risk_volatility_scale,
        risk_trials=risk_trials,
    )


def render_sidebar_and_run() -> tuple[SidebarConfig, DashboardRun]:
    market_data = get_market_data()
    reference_profiles = get_reference_profiles()
    config = render_sidebar(market_data, reference_profiles)
    run = get_dashboard_run(
        node=config.node,
        year=config.year,
        load_profile_id=config.load_profile_id,
        user_inputs=config.user_inputs,
        risk_volatility_scale=config.risk_volatility_scale,
        risk_trials=config.risk_trials,
    )
    return config, run
