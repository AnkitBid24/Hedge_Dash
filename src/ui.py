from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from .app_shell import BATTERY_PAGE_PATH, STRATEGY_PAGE_PATH, apply_sidebar_width
from .dashboard import available_profile_options, available_years
from .models.inputs import UserInputs


@dataclass(slots=True)
class SidebarConfig:
    node: str
    year: int
    load_profile_id: str
    risk_volatility_scale: float
    risk_trials: int
    user_inputs: UserInputs


def _sidebar_section(title: str) -> None:
    st.write("")
    st.markdown("---")
    st.markdown(f"#### {title}")


def _render_navigation() -> None:
    nav_col1, nav_col2 = st.columns(2, gap="small")
    with nav_col1:
        if st.button("Strategy", use_container_width=True, type="secondary"):
            st.switch_page(STRATEGY_PAGE_PATH)
    with nav_col2:
        if st.button("Battery", use_container_width=True, type="secondary"):
            st.switch_page(BATTERY_PAGE_PATH)


def _render_study_inputs(
    market_df: pd.DataFrame,
    *,
    year_options: list[int],
    profile_ids: list[str],
    profile_name_by_id: dict[str, str],
) -> tuple[str, int, str, float]:
    st.write("")
    st.markdown("#### Study Parameters")

    col_node, col_year = st.columns(2)
    with col_node:
        node = st.selectbox("Node", options=sorted(market_df["node"].unique().tolist()), key="node")
    with col_year:
        year = int(st.selectbox("Year", options=year_options, index=max(0, len(year_options) - 2), key="year"))

    load_profile_id = st.selectbox(
        "Facility type",
        options=profile_ids,
        format_func=lambda profile_id: profile_name_by_id[profile_id],
        key="load_profile_id",
    )
    annual_consumption_mwh = st.number_input(
        "Annual consumption (MWh)",
        min_value=0.0,
        value=250000.0,
        step=5000.0,
        key="annual_consumption_mwh",
    )
    return node, year, load_profile_id, annual_consumption_mwh


def _render_procurement_inputs() -> tuple[float, float, float]:
    _sidebar_section("Procurement")
    hedge_percentage = st.slider(
        "Hedge %", min_value=0, max_value=100, value=80, step=5, key="hedge_percentage",
    )
    hedge_price = st.number_input(
        "Hedge price ($/MWh)", min_value=0.0, value=45.0, step=1.0, key="hedge_price",
    )
    solar_capacity_mw = st.number_input(
        "Solar (MW)", min_value=0.0, value=10.0, step=1.0, key="solar_capacity_mw",
    )
    return float(hedge_percentage), hedge_price, solar_capacity_mw


def _render_battery_inputs() -> dict[str, float | int]:
    _sidebar_section("Battery")
    bat_col1, bat_col2 = st.columns(2)
    with bat_col1:
        battery_energy_capacity_mwh = st.number_input(
            "Energy (MWh)", min_value=0.0, value=40.0, step=1.0, key="battery_energy_capacity_mwh",
        )
    with bat_col2:
        battery_power_rating_mw = st.number_input(
            "Power (MW)", min_value=0.0, value=20.0, step=1.0, key="battery_power_rating_mw",
        )

    battery_efficiency = st.slider(
        "Round-trip efficiency", min_value=0.50, max_value=0.99, value=0.90, step=0.01, key="battery_efficiency",
    )

    soc_col1, soc_col2 = st.columns(2)
    with soc_col1:
        battery_min_soc = st.slider(
            "Min SOC", min_value=0.0, max_value=0.5, value=0.1, step=0.05, key="battery_min_soc",
        )
    with soc_col2:
        battery_max_soc = st.slider(
            "Max SOC", min_value=0.5, max_value=1.0, value=0.9, step=0.05, key="battery_max_soc",
        )

    fin_col1, fin_col2 = st.columns(2)
    with fin_col1:
        battery_capex_per_kwh = st.number_input(
            "Capex ($/kWh)", min_value=0.0, value=250.0, step=10.0, key="battery_capex_per_kwh",
        )
    with fin_col2:
        battery_opex_annual = st.number_input(
            "Opex ($/yr)", min_value=0.0, value=500000.0, step=10000.0, key="battery_opex_annual",
        )

    battery_life_years = int(
        st.number_input("Life (years)", min_value=1, value=15, step=1, key="battery_life_years")
    )
    return {
        "battery_energy_capacity_mwh": battery_energy_capacity_mwh,
        "battery_power_rating_mw": battery_power_rating_mw,
        "battery_efficiency": battery_efficiency,
        "battery_min_soc": battery_min_soc,
        "battery_max_soc": battery_max_soc,
        "battery_capex_per_kwh": battery_capex_per_kwh,
        "battery_opex_annual": battery_opex_annual,
        "battery_life_years": battery_life_years,
    }


def _render_risk_inputs() -> tuple[float, int]:
    _sidebar_section("Risk")
    risk_volatility_scale = st.slider(
        "Profit volatility scale", min_value=0.0, max_value=1.0, value=0.25, step=0.05, key="risk_volatility_scale",
    )
    risk_trials = int(
        st.select_slider("MC trials", options=[250, 500, 1000, 2500, 5000], value=1000, key="risk_trials")
    )
    return risk_volatility_scale, risk_trials


def render_sidebar(market_df: pd.DataFrame, reference_profiles_df: pd.DataFrame) -> SidebarConfig:
    year_options = available_years(market_df)
    profile_options = available_profile_options(reference_profiles_df)
    profile_name_by_id = {profile_id: profile_name for profile_id, profile_name in profile_options}
    profile_ids = [profile_id for profile_id, _ in profile_options]

    with st.sidebar:
        apply_sidebar_width()
        _render_navigation()
        node, year, load_profile_id, annual_consumption_mwh = _render_study_inputs(
            market_df,
            year_options=year_options,
            profile_ids=profile_ids,
            profile_name_by_id=profile_name_by_id,
        )
        hedge_percentage, hedge_price, solar_capacity_mw = _render_procurement_inputs()
        battery_inputs = _render_battery_inputs()
        risk_volatility_scale, risk_trials = _render_risk_inputs()

    return SidebarConfig(
        node=node,
        year=year,
        load_profile_id=load_profile_id,
        risk_volatility_scale=risk_volatility_scale,
        risk_trials=risk_trials,
        user_inputs=UserInputs(
            annual_consumption_mwh=annual_consumption_mwh,
            hedge_percentage=hedge_percentage,
            hedge_price=hedge_price,
            solar_capacity_mw=solar_capacity_mw,
            battery_energy_capacity_mwh=float(battery_inputs["battery_energy_capacity_mwh"]),
            battery_power_rating_mw=float(battery_inputs["battery_power_rating_mw"]),
            battery_efficiency=float(battery_inputs["battery_efficiency"]),
            battery_min_soc=float(battery_inputs["battery_min_soc"]),
            battery_max_soc=float(battery_inputs["battery_max_soc"]),
            battery_capex_per_kwh=float(battery_inputs["battery_capex_per_kwh"]),
            battery_opex_annual=float(battery_inputs["battery_opex_annual"]),
            battery_life_years=int(battery_inputs["battery_life_years"]),
        ),
    )
