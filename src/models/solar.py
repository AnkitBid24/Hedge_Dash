from __future__ import annotations

import numpy as np
import pandas as pd

from ..data.schema import SUPPORTED_NODES


NODE_SCALE = {
    "Houston": 0.98,
    "North": 0.95,
    "South": 1.0,
    "West": 1.08,
}


def build_solar_profile(
    index: pd.DatetimeIndex,
    node: str,
    solar_capacity_mw: float,
) -> pd.Series:
    """Return a simple deterministic solar generation profile."""
    if node not in SUPPORTED_NODES:
        raise ValueError(f"Unsupported node: {node}")

    hour_angle = ((index.hour + index.minute / 60.0) - 6.0) / 12.0 * np.pi
    daylight_shape = np.clip(np.sin(hour_angle), 0.0, None)

    seasonal_angle = (index.dayofyear - 80) / 365.0 * 2.0 * np.pi
    seasonal_scale = 0.7 + 0.3 * np.clip(np.sin(seasonal_angle), 0.0, None)

    generation = float(solar_capacity_mw) * daylight_shape * seasonal_scale * NODE_SCALE[node]

    return pd.Series(generation, index=index, dtype=float, name="solar_mw")
