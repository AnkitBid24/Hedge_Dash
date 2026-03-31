from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Iterable, Mapping

import pandas as pd
import plotly.graph_objects as go

from .common import apply_standard_layout, require_columns


def build_battery_economics_chart(metrics: object) -> go.Figure:
    """Build a bar chart from battery financial metrics."""
    metric_values = _normalize_metrics(metrics)
    economics_frame = pd.DataFrame(
        {
            "metric": [
                "Avoided Grid Cost",
                "Charging Cost",
                "Annual Opex",
                "Annual Net Value",
                "Capex",
                "Cumulative Profit",
            ],
            "value": [
                metric_values["annual_avoided_grid_cost"],
                -metric_values["annual_charging_cost"],
                -metric_values["annual_opex"],
                metric_values["annual_net_value"],
                -metric_values["capex"],
                metric_values["cumulative_profit"],
            ],
        }
    )
    economics_frame["color"] = economics_frame["value"].map(
        lambda value: "#1f77b4" if value >= 0 else "#d62728"
    )

    figure = go.Figure()
    figure.add_trace(
        go.Bar(
            x=economics_frame["value"],
            y=economics_frame["metric"],
            orientation="h",
            marker={"color": economics_frame["color"]},
            name="Battery Economics",
            hovertemplate="%{y}: $%{x:,.0f}<extra></extra>",
        )
    )
    apply_standard_layout(
        figure,
        title="Battery Economics Summary",
        xaxis_title="Value ($)",
        yaxis_title="",
        margin={"t": 50, "b": 40, "l": 40, "r": 20},
    )
    return figure


def build_cumulative_profit_chart(
    yearly_profit: pd.DataFrame,
    *,
    x_col: str = "year",
    y_col: str = "cumulative_profit",
) -> go.Figure:
    """Build a cumulative profit line chart."""
    chart_data = pd.DataFrame(yearly_profit).copy()
    require_columns(chart_data, [x_col, y_col])
    chart_data = chart_data.sort_values(x_col, kind="stable")

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=chart_data[x_col],
            y=chart_data[y_col],
            mode="lines+markers",
            name="Cumulative Profit",
        )
    )
    apply_standard_layout(
        figure,
        title="Cumulative Battery Profit",
        xaxis_title="Year",
        yaxis_title="Cumulative Profit ($)",
    )
    return figure


def build_profit_distribution_chart(profits: Iterable[float], *, nbins: int = 20) -> go.Figure:
    """Build a histogram for simulated battery profits."""
    profit_series = pd.Series(list(profits), dtype=float)
    if profit_series.empty:
        raise ValueError("profits must not be empty")

    figure = go.Figure()
    figure.add_trace(
        go.Histogram(
            x=profit_series,
            nbinsx=int(nbins),
            name="Profit Distribution",
        )
    )
    apply_standard_layout(
        figure,
        title="Battery Profit Distribution",
        xaxis_title="Profit ($)",
        yaxis_title="Count",
    )
    return figure


def _normalize_metrics(metrics: object) -> Mapping[str, float]:
    if is_dataclass(metrics):
        return asdict(metrics)
    if isinstance(metrics, Mapping):
        return metrics
    raise ValueError("metrics must be a dataclass or mapping")
