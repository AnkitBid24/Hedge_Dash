from __future__ import annotations

import pandas as pd


DEFAULT_GRID_EMISSIONS_TONS_PER_MWH = 0.4


def calculate_grid_emissions(
    purchased_mwh: pd.Series,
    emissions_rate_tons_per_mwh: float = DEFAULT_GRID_EMISSIONS_TONS_PER_MWH,
) -> pd.Series:
    """Return deterministic hourly emissions for grid purchases."""
    if emissions_rate_tons_per_mwh < 0:
        raise ValueError("emissions_rate_tons_per_mwh must be non-negative")

    return purchased_mwh.astype(float) * float(emissions_rate_tons_per_mwh)
