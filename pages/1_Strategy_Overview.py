import streamlit as st

from src.app_shell import apply_page_chrome
from src.dashboard import build_net_load_scatter_frame, build_scenario_summary_frame
from src.page_utils import render_sidebar_and_run
from src.visuals.hedge_charts import build_hedge_scatter_chart, build_net_load_price_chart
from src.visuals.kpis import format_currency_metric, format_number_metric
from src.visuals.volatility_charts import build_daily_spread_chart

apply_page_chrome()

config, run = render_sidebar_and_run()

st.markdown(f"## ERCOT Strategy Overview | {config.node} {config.year}")
st.caption(
    f"Load profile: **{config.load_profile_id}** · "
    f"Consumption: **{config.user_inputs.annual_consumption_mwh:,.0f} MWh/yr** · "
    f"Solar: **{config.user_inputs.solar_capacity_mw:.1f} MW** · "
    f"Hedge: **{config.user_inputs.hedge_percentage:.0f}%** @ **${config.user_inputs.hedge_price:,.2f}/MWh**"
)

summary = build_scenario_summary_frame(run)

kpi_row_one = st.columns(3, gap="large")
with kpi_row_one[0]:
    st.metric(
        "BAU Total Bill",
        format_currency_metric(run.bau_result.total_cost, decimals=0),
    )
with kpi_row_one[1]:
    st.metric(
        "Merchant Total Bill",
        format_currency_metric(run.merchant_result.total_cost, decimals=0),
    )
with kpi_row_one[2]:
    st.metric(
        "Hedge + Assets Bill",
        format_currency_metric(run.assets_result.total_cost, decimals=0),
        delta=format_currency_metric(
            run.assets_result.total_cost - run.bau_result.total_cost, decimals=0
        ),
    )

st.write("")

kpi_row_two = st.columns(2, gap="large")
with kpi_row_two[0]:
    st.metric(
        "Breakeven Hedge Price",
        f"${run.breakeven_hedge_price:,.2f}/MWh",
        help="At 100% hedge, this price matches full merchant cost for the current demand profile.",
    )
with kpi_row_two[1]:
    st.metric(
        "Emissions (BAU)",
        f"{format_number_metric(run.bau_result.total_emissions_tons, decimals=0)} tCO\u2082",
        delta=f"{run.assets_result.total_emissions_tons - run.bau_result.total_emissions_tons:,.0f} tCO\u2082",
    )

st.divider()

scatter_frame = build_net_load_scatter_frame(run)

fig_scatter = build_net_load_price_chart(
    scatter_frame,
    breakeven_price=run.breakeven_hedge_price,
)
fig_scatter.update_layout(height=560)
st.plotly_chart(fig_scatter, use_container_width=True)

st.divider()

lower_row = st.columns([0.9, 1.1], gap="large")
with lower_row[0]:
    fig_sweep = build_hedge_scatter_chart(run.hedge_sweep)
    fig_sweep.update_layout(height=420)
    st.plotly_chart(fig_sweep, use_container_width=True)

with lower_row[1]:
    st.markdown("#### Load, Solar, and Net Load")
    st.line_chart(
        {
            "Load (MWh)": run.load_mwh.head(24 * 14),
            "Solar (MWh)": run.solar_mwh.head(24 * 14),
            "Net Load (MWh)": run.net_load_mwh.head(24 * 14),
        },
        height=420,
    )

st.divider()

spread_percentiles = {
    "DAM P65": float(run.daily_spreads["dam_spread"].quantile(0.65)),
    "DAM P95": float(run.daily_spreads["dam_spread"].quantile(0.95)),
    "RT P65": float(run.daily_spreads["rt_spread"].quantile(0.65)),
    "RT P95": float(run.daily_spreads["rt_spread"].quantile(0.95)),
}

fig_vol = build_daily_spread_chart(run.daily_spreads, percentile_overlays=spread_percentiles)
fig_vol.update_layout(height=460)
st.plotly_chart(fig_vol, use_container_width=True)

spread_cols = st.columns(4, gap="large")
spread_cols[0].metric("DAM P65", f"${spread_percentiles['DAM P65']:,.2f}/MWh")
spread_cols[1].metric("DAM P95", f"${spread_percentiles['DAM P95']:,.2f}/MWh")
spread_cols[2].metric("RT P65", f"${spread_percentiles['RT P65']:,.2f}/MWh")
spread_cols[3].metric("RT P95", f"${spread_percentiles['RT P95']:,.2f}/MWh")

st.divider()

st.markdown("#### Scenario Comparison")
st.dataframe(
    summary.style.format(
        {
            "total_bill_$": "${:,.0f}",
            "average_cost_$_per_mwh": "${:,.2f}",
            "consumption_mwh": "{:,.0f}",
            "emissions_tons": "{:,.0f}",
            "delta_vs_bau_$": "${:,.0f}",
            "delta_vs_bau_emissions_tons": "{:,.0f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
    height=180,
)
