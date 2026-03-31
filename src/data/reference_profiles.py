from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

PROFILE_ID_COLUMN = "profile_id"
PROFILE_NAME_COLUMN = "profile_name"
HOUR_OF_YEAR_COLUMN = "hour_of_year"
NORMALIZED_LOAD_COLUMN = "normalized_load_fraction"
SOURCE_COLUMN = "source"
SOURCE_URL_COLUMN = "source_url"

REQUIRED_PROFILE_COLUMNS = (
    PROFILE_ID_COLUMN,
    PROFILE_NAME_COLUMN,
    HOUR_OF_YEAR_COLUMN,
    NORMALIZED_LOAD_COLUMN,
    SOURCE_COLUMN,
    SOURCE_URL_COLUMN,
)


def load_reference_profiles(path: str | Path) -> pd.DataFrame:
    """Load and validate bundled reference load profiles."""
    data_path = Path(path)
    suffix = data_path.suffix.lower()

    if suffix == ".csv":
        df = pd.read_csv(data_path)
    elif suffix == ".parquet":
        df = pd.read_parquet(data_path)
    else:
        raise ValueError("reference load profile file must be CSV or Parquet")

    return validate_reference_profiles(df)


def validate_reference_profiles(df: pd.DataFrame) -> pd.DataFrame:
    """Validate normalized hourly reference load profiles."""
    missing_columns = [column for column in REQUIRED_PROFILE_COLUMNS if column not in df.columns]
    if missing_columns:
        missing_list = ", ".join(sorted(missing_columns))
        raise ValueError(f"df is missing required columns: {missing_list}")

    normalized = df.loc[:, REQUIRED_PROFILE_COLUMNS].copy()
    normalized[PROFILE_ID_COLUMN] = normalized[PROFILE_ID_COLUMN].astype(str).str.strip()
    normalized[PROFILE_NAME_COLUMN] = normalized[PROFILE_NAME_COLUMN].astype(str).str.strip()
    normalized[SOURCE_COLUMN] = normalized[SOURCE_COLUMN].astype(str).str.strip()
    normalized[SOURCE_URL_COLUMN] = normalized[SOURCE_URL_COLUMN].astype(str).str.strip()
    normalized[HOUR_OF_YEAR_COLUMN] = pd.to_numeric(
        normalized[HOUR_OF_YEAR_COLUMN],
        errors="raise",
    ).astype(int)
    normalized[NORMALIZED_LOAD_COLUMN] = pd.to_numeric(
        normalized[NORMALIZED_LOAD_COLUMN],
        errors="raise",
    ).astype(float)

    if (normalized[PROFILE_ID_COLUMN] == "").any():
        raise ValueError("profile_id must not be empty")
    if (normalized[PROFILE_NAME_COLUMN] == "").any():
        raise ValueError("profile_name must not be empty")
    if normalized[HOUR_OF_YEAR_COLUMN].lt(0).any():
        raise ValueError("hour_of_year must be non-negative")
    if not normalized[NORMALIZED_LOAD_COLUMN].map(lambda value: math.isfinite(float(value))).all():
        raise ValueError("normalized_load_fraction must contain only finite values")
    if normalized[NORMALIZED_LOAD_COLUMN].lt(0.0).any():
        raise ValueError("normalized_load_fraction must be non-negative")

    grouped = normalized.sort_values(
        [PROFILE_ID_COLUMN, HOUR_OF_YEAR_COLUMN],
        kind="stable",
    ).groupby(PROFILE_ID_COLUMN, sort=False)

    validated_groups: list[pd.DataFrame] = []
    for _, profile_df in grouped:
        hour_values = profile_df[HOUR_OF_YEAR_COLUMN].to_list()
        expected_hours = list(range(len(profile_df)))
        if hour_values != expected_hours:
            raise ValueError("hour_of_year must start at 0 and be contiguous within each profile")

        total_fraction = float(profile_df[NORMALIZED_LOAD_COLUMN].sum())
        if total_fraction <= 0.0:
            raise ValueError("normalized_load_fraction must sum to a positive value")
        if abs(total_fraction - 1.0) > 1e-6:
            raise ValueError("normalized_load_fraction must sum to 1.0 within each profile")

        validated_groups.append(profile_df.reset_index(drop=True))

    if not validated_groups:
        raise ValueError("df must contain at least one reference load profile")

    return pd.concat(validated_groups, ignore_index=True)
