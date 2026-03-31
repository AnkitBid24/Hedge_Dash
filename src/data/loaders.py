"""Helpers for loading and validating hourly ERCOT data."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from .schema import (
    DAM_PRICE_COLUMN,
    DAY_COLUMN,
    HOUR_COLUMN,
    MONTH_COLUMN,
    NODE_COLUMN,
    REQUIRED_HOURLY_COLUMNS,
    RT_PRICE_COLUMN,
    SUPPORTED_NODES,
    TIMESTAMP_COLUMN,
    YEAR_COLUMN,
)


def load_hourly_data(path: str | Path) -> pd.DataFrame:
    """Read supported hourly data files and return normalized rows."""
    data_path = Path(path)
    suffix = data_path.suffix.lower()

    if suffix == ".csv":
        df = pd.read_csv(data_path)
    elif suffix in {".parquet", ".pq"}:
        df = pd.read_parquet(data_path)
    else:
        raise ValueError(f"Unsupported hourly data file type: {suffix}")

    return validate_hourly_data(df)


def validate_hourly_data(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and normalize an hourly ERCOT price dataframe."""
    missing_columns = [column for column in REQUIRED_HOURLY_COLUMNS if column not in df.columns]
    if missing_columns:
        missing_list = ", ".join(missing_columns)
        raise ValueError(f"Missing required hourly data columns: {missing_list}")

    ordered_columns = list(REQUIRED_HOURLY_COLUMNS) + [
        column for column in df.columns if column not in REQUIRED_HOURLY_COLUMNS
    ]
    normalized = df.loc[:, ordered_columns].copy()
    normalized[TIMESTAMP_COLUMN] = pd.to_datetime(normalized[TIMESTAMP_COLUMN], errors="raise")
    normalized[YEAR_COLUMN] = normalized[TIMESTAMP_COLUMN].dt.year
    normalized[MONTH_COLUMN] = normalized[TIMESTAMP_COLUMN].dt.month
    normalized[DAY_COLUMN] = normalized[TIMESTAMP_COLUMN].dt.day
    normalized[HOUR_COLUMN] = normalized[TIMESTAMP_COLUMN].dt.hour
    for price_column in (DAM_PRICE_COLUMN, RT_PRICE_COLUMN):
        normalized[price_column] = pd.to_numeric(normalized[price_column], errors="raise")
        if not normalized[price_column].map(math.isfinite).all():
            raise ValueError(f"{price_column} must contain only finite numeric values")

    invalid_nodes = sorted(set(normalized["node"].astype(str)) - set(SUPPORTED_NODES))
    if invalid_nodes:
        invalid_list = ", ".join(invalid_nodes)
        raise ValueError(f"Unsupported ERCOT nodes: {invalid_list}")

    return normalized.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)


def filter_hourly_data(
    df: pd.DataFrame,
    *,
    node: str | None = None,
    year: int | None = None,
) -> pd.DataFrame:
    """Return hourly rows filtered to a single node and/or year."""
    filtered = df.copy()

    if node is not None:
        filtered = filtered.loc[filtered[NODE_COLUMN] == node]

    if year is not None:
        filtered = filtered.loc[filtered[YEAR_COLUMN] == year]

    return filtered.reset_index(drop=True)
