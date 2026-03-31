from __future__ import annotations

import math

import pandas as pd


def compute_daily_spreads(df: pd.DataFrame) -> pd.DataFrame:
    """Return daily DAM and RT price spreads from hourly price data."""
    required_columns = {"timestamp", "dam_price", "rt_price"}
    missing_columns = required_columns.difference(df.columns)
    if missing_columns:
        missing_list = ", ".join(sorted(missing_columns))
        raise ValueError(f"df is missing required columns: {missing_list}")

    analytics_df = df.loc[:, ["timestamp", "dam_price", "rt_price"]].copy()
    analytics_df["timestamp"] = pd.to_datetime(analytics_df["timestamp"])
    _validate_finite_series(analytics_df["dam_price"], name="dam_price")
    _validate_finite_series(analytics_df["rt_price"], name="rt_price")

    daily_spreads = (
        analytics_df.assign(day=analytics_df["timestamp"].dt.normalize())
        .groupby("day", as_index=False)
        .agg(
            dam_spread=("dam_price", _spread),
            rt_spread=("rt_price", _spread),
        )
    )
    return daily_spreads


def compute_load_weighted_price_percentiles(
    prices: pd.Series,
    net_load_mwh: pd.Series,
) -> dict[str, float]:
    """Return load-weighted price percentile thresholds."""
    price_series = pd.Series(prices, dtype=float)
    load_series = pd.Series(net_load_mwh, dtype=float)

    if len(price_series) != len(load_series):
        raise ValueError("prices and net_load_mwh must have the same length")
    if price_series.empty:
        raise ValueError("prices and net_load_mwh must not be empty")

    _validate_finite_series(price_series, name="prices")
    _validate_finite_series(load_series, name="net_load_mwh")

    if (load_series < 0).any():
        raise ValueError("net_load_mwh must be non-negative")

    total_weight = float(load_series.sum())
    if total_weight <= 0:
        raise ValueError("net_load_mwh must sum to a positive value")

    sorted_pairs = pd.DataFrame({"price": price_series, "weight": load_series}).sort_values(
        by="price",
        kind="stable",
    )
    cumulative_weight = sorted_pairs["weight"].cumsum() / total_weight

    return {
        "p65": float(sorted_pairs.loc[cumulative_weight >= 0.65, "price"].iloc[0]),
        "p95": float(sorted_pairs.loc[cumulative_weight >= 0.95, "price"].iloc[0]),
    }


def _spread(values: pd.Series) -> float:
    return float(values.max() - values.min())


def _validate_finite_series(values: pd.Series, name: str) -> None:
    if not values.map(lambda value: math.isfinite(float(value))).all():
        raise ValueError(f"{name} must contain only finite values")
