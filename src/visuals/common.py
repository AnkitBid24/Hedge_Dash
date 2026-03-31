from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

DEFAULT_MARGIN = {"t": 50, "b": 40, "l": 60, "r": 20}


def require_columns(df: pd.DataFrame, columns: list[str]) -> None:
    missing_columns = [column for column in columns if column not in df.columns]
    if missing_columns:
        missing_list = ", ".join(sorted(missing_columns))
        raise ValueError(f"df is missing required columns: {missing_list}")


def apply_standard_layout(
    figure: go.Figure,
    *,
    title: str,
    xaxis_title: str,
    yaxis_title: str,
    showlegend: bool = False,
    margin: dict[str, int] | None = None,
    legend: dict[str, object] | None = None,
) -> go.Figure:
    figure.update_layout(
        template="plotly_white",
        title=title,
        xaxis_title=xaxis_title,
        yaxis_title=yaxis_title,
        showlegend=showlegend,
        margin=margin or DEFAULT_MARGIN,
        legend=legend,
    )
    return figure
