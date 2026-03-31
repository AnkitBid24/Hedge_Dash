import streamlit as st

from src.app_shell import apply_page_chrome
from src.page_utils import render_sidebar_and_run
from src.visuals.battery_charts import (
    build_battery_economics_chart,
    build_cumulative_profit_chart,
    build_profit_distribution_chart,
)
from src.visuals.kpis import format_currency_metric

apply_page_chrome()

config, run = render_sidebar_and_run()
battery_metrics = run.assets_result.battery_metrics

st.markdown(f"## Battery Economics & Risk | {config.node} {config.year}")
st.caption(
    f"Battery: **{config.user_inputs.battery_energy_capacity_mwh:.0f} MWh** / "
    f"**{config.user_inputs.battery_power_rating_mw:.0f} MW** · "
    f"Efficiency: **{config.user_inputs.battery_efficiency:.0%}** · "
    f"Capex: **${config.user_inputs.battery_capex_per_kwh:,.0f}/kWh** · "
    f"Life: **{config.user_inputs.battery_life_years} yr**"
)

if battery_metrics is None:
    st.warning("Battery metrics unavailable. Set battery capacity and power above zero.")
else:
    kpi_row_one = st.columns(3, gap="large")
    kpi_row_one[0].metric("Annual Net Value", format_currency_metric(battery_metrics.annual_net_value, decimals=0))
    kpi_row_one[1].metric("Avoided Grid Cost", format_currency_metric(battery_metrics.annual_avoided_grid_cost, decimals=0))
    kpi_row_one[2].metric("Capex", format_currency_metric(battery_metrics.capex, decimals=0))

    st.write("")

    kpi_row_two = st.columns(2, gap="large")
    kpi_row_two[0].metric(
        "Breakeven Year",
        "Not reached" if battery_metrics.breakeven_year is None else f"Year {battery_metrics.breakeven_year}",
    )
    kpi_row_two[1].metric("CVaR 95%", format_currency_metric(run.cvar_95, decimals=0))

    st.divider()

    fig_econ = build_battery_economics_chart(battery_metrics)
    fig_econ.update_layout(height=430)
    st.plotly_chart(fig_econ, use_container_width=True)

    st.divider()

    mid_row = st.columns(2, gap="large")
    with mid_row[0]:
        fig_profit = build_cumulative_profit_chart(run.cumulative_profit)
        fig_profit.update_layout(height=420)
        st.plotly_chart(fig_profit, use_container_width=True)
    with mid_row[1]:
        fig_dist = build_profit_distribution_chart(run.simulated_profits)
        fig_dist.update_layout(height=420)
        st.plotly_chart(fig_dist, use_container_width=True)

    st.divider()

    st.markdown("#### Battery Dispatch | First 7 Days")
    st.line_chart(
        {
            "Charge (MWh)": run.battery_dispatch.charge_mwh.head(24 * 7),
            "Discharge (MWh)": run.battery_dispatch.discharge_mwh.head(24 * 7),
            "SOC (MWh)": run.battery_dispatch.state_of_charge_mwh.head(24 * 7),
        },
        height=420,
    )
