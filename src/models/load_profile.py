from __future__ import annotations

import math

import numpy as np
import pandas as pd


def build_flat_load_profile(index: pd.DatetimeIndex, annual_mwh: float) -> pd.Series:
    """Return a flat hourly load profile scaled from an annual total."""
    if len(index) == 0:
        raise ValueError("index must contain at least one timestamp")

    annual_mwh_value = float(annual_mwh)
    if not math.isfinite(annual_mwh_value):
        raise ValueError("annual_mwh must be finite")

    hourly_mwh = annual_mwh_value / len(index)

    return pd.Series(hourly_mwh, index=index, dtype=float, name="load_mwh")


def build_shaped_load_profile(
    index: pd.DatetimeIndex,
    annual_mwh: float,
    normalized_shape,
) -> pd.Series:
    """Scale a normalized load shape to an annual energy total."""
    if len(index) == 0:
        raise ValueError("index must contain at least one timestamp")

    annual_mwh_value = float(annual_mwh)
    if not math.isfinite(annual_mwh_value):
        raise ValueError("annual_mwh must be finite")

    shape = pd.Series(normalized_shape, dtype=float).reset_index(drop=True)
    if shape.empty:
        raise ValueError("normalized_shape must contain at least one value")
    if not np.isfinite(shape).all():
        raise ValueError("normalized_shape must contain only finite values")
    if (shape < 0.0).any():
        raise ValueError("normalized_shape must be non-negative")

    shape_total = float(shape.sum())
    if shape_total <= 0.0:
        raise ValueError("normalized_shape must sum to a positive value")

    if len(shape) == len(index):
        aligned_shape = shape
    else:
        source_positions = np.linspace(0.0, len(shape) - 1, num=len(shape))
        target_positions = np.linspace(0.0, len(shape) - 1, num=len(index))
        aligned_shape = pd.Series(
            np.interp(target_positions, source_positions, shape.to_numpy()),
            dtype=float,
        )

    weights = aligned_shape / float(aligned_shape.sum())
    return pd.Series(weights.to_numpy() * annual_mwh_value, index=index, dtype=float, name="load_mwh")
