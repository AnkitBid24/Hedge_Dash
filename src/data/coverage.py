"""Coverage summaries for hourly ERCOT data."""

from __future__ import annotations

import pandas as pd

from .loaders import filter_hourly_data
from .schema import TIMESTAMP_COLUMN


def _expected_hourly_index(year: int) -> pd.DatetimeIndex:
    start = pd.Timestamp(year=year, month=1, day=1, hour=0)
    end = pd.Timestamp(year=year + 1, month=1, day=1, hour=0)
    return pd.date_range(start=start, end=end, freq="h", inclusive="left")


def summarize_hourly_coverage(df: pd.DataFrame, node: str, year: int) -> dict[str, int | float | str]:
    """Summarize hourly row coverage for a selected node and calendar year."""
    filtered = filter_hourly_data(df, node=node, year=year)

    if filtered.empty:
        available_hours = 0
        duplicate_hours = 0
    else:
        timestamps = pd.to_datetime(filtered[TIMESTAMP_COLUMN], errors="raise")
        available_hours = int(timestamps.nunique())
        duplicate_hours = int(timestamps.duplicated().sum())

    expected_index = _expected_hourly_index(year)
    expected_hours = len(expected_index)
    missing_hours = expected_hours - available_hours
    coverage_pct = round((available_hours / expected_hours) * 100, 2) if expected_hours else 0.0

    return {
        "node": node,
        "year": year,
        "expected_hours": expected_hours,
        "available_hours": available_hours,
        "missing_hours": missing_hours,
        "duplicate_hours": duplicate_hours,
        "coverage_pct": coverage_pct,
    }
