from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .common import apply_standard_layout, require_columns


def build_daily_spread_chart(
    spreads: pd.DataFrame,
    *,
    day_col: str = "day",
    dam_col: str = "dam_spread",
    rt_col: str = "rt_spread",
    percentile_overlays: dict[str, float] | None = None,
) -> go.Figure:
    """Build a two-series daily spread chart."""
    chart_data = pd.DataFrame(spreads).copy()
    require_columns(chart_data, [day_col, dam_col, rt_col])
    chart_data[day_col] = pd.to_datetime(chart_data[day_col])
    chart_data = chart_data.sort_values(day_col, kind="stable")

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=chart_data[day_col],
            y=chart_data[dam_col],
            mode="lines",
            name="DAM Spread",
            line={"width": 2.2},
        )
    )
    figure.add_trace(
        go.Scatter(
            x=chart_data[day_col],
            y=chart_data[rt_col],
            mode="lines",
            name="RT Spread",
            line={"width": 2.2},
        )
    )
    apply_standard_layout(
        figure,
        title="Daily Market Volatility",
        xaxis_title="Day",
        yaxis_title="Spread ($/MWh)",
        showlegend=True,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0.0},
        margin={"t": 70, "b": 40, "l": 60, "r": 20},
    )
    if percentile_overlays:
        for label, value in percentile_overlays.items():
            figure.add_hline(
                y=float(value),
                line_dash="dot",
                annotation_text=label,
                annotation_position="top left",
            )
    return figure
