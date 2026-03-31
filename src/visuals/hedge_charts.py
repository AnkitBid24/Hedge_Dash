from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .common import apply_standard_layout, require_columns


def build_hedge_scatter_chart(
    outcomes: pd.DataFrame,
    *,
    x_col: str = "hedge_pct",
    y_col: str = "total_cost",
    label_col: str = "label",
) -> go.Figure:
    """Build a simple scatter chart for hedge outcomes."""
    chart_data = pd.DataFrame(outcomes).copy()
    require_columns(chart_data, [x_col, y_col])

    mode = "markers"
    text = None
    if label_col in chart_data.columns:
        mode = "markers+text"
        text = chart_data[label_col].astype(str)

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=chart_data[x_col],
            y=chart_data[y_col],
            text=text,
            mode=mode,
            textposition="top center",
            marker={"size": 10, "color": chart_data[y_col], "showscale": False},
            name="Hedge Outcomes",
        )
    )
    apply_standard_layout(
        figure,
        title="Hedge Cost Outcomes",
        xaxis_title="Hedge Percentage (%)",
        yaxis_title="Total Cost ($)",
    )
    return figure


def build_net_load_price_chart(
    hourly_data: pd.DataFrame,
    *,
    x_col: str = "net_load_mwh",
    y_col: str = "dam_price",
    hour_col: str = "hour",
    breakeven_price: float | None = None,
) -> go.Figure:
    """Build a scatter chart of hourly net load vs DAM price, colored by hour."""
    chart_data = pd.DataFrame(hourly_data).copy()
    require_columns(chart_data, [x_col, y_col])

    has_hour = hour_col in chart_data.columns
    color_values = chart_data[hour_col] if has_hour else chart_data[y_col]

    figure = go.Figure()
    figure.add_trace(
        go.Scattergl(
            x=chart_data[x_col],
            y=chart_data[y_col],
            mode="markers",
            marker={
                "size": 4,
                "opacity": 0.65,
                "color": color_values,
                "colorscale": "Viridis",
                "colorbar": {"title": "Hour", "thickness": 15, "len": 0.6} if has_hour else {},
                "showscale": has_hour,
                "cmin": 0 if has_hour else None,
                "cmax": 23 if has_hour else None,
            },
            name="Hourly points",
            hovertemplate=(
                "Net Load: %{x:,.1f} MWh<br>"
                "DAM Price: $%{y:,.2f}/MWh<br>"
                "Hour: %{marker.color}<extra></extra>"
            ),
        )
    )

    if breakeven_price is not None:
        figure.add_hline(
            y=float(breakeven_price),
            line_dash="dash",
            line_color="#d62728",
            line_width=2,
            annotation_text=f"Breakeven: ${breakeven_price:,.2f}/MWh",
            annotation_position="top left",
            annotation_font_color="#d62728",
        )

    apply_standard_layout(
        figure,
        title="Hourly Net Load vs Day-Ahead Market Price",
        xaxis_title="Net Load (MWh)",
        yaxis_title="DAM Price ($/MWh)",
    )
    return figure
