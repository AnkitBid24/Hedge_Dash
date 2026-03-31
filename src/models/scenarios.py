from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from ..data.schema import DAM_PRICE_COLUMN, TIMESTAMP_COLUMN
from .battery_lp import optimize_battery_dispatch
from .emissions import calculate_grid_emissions
from .finance import BatteryFinancialMetrics, build_battery_financial_metrics


@dataclass(slots=True)
class ScenarioResult:
    total_cost: float
    average_cost: float
    total_consumption_mwh: float
    total_emissions_tons: float
    cost_delta_vs_baseline: float | None = None
    emissions_delta_vs_baseline: float | None = None
    battery_metrics: BatteryFinancialMetrics | None = None


def run_merchant_scenario(df: pd.DataFrame, load_mwh: pd.Series) -> ScenarioResult:
    """Price all hourly load at day-ahead market prices."""
    _, prices, load = _prepare_market_inputs(df=df, load_mwh=load_mwh)

    purchased_mwh = load
    total_cost = float((purchased_mwh * prices).sum())

    return _build_result(load_mwh=load, purchased_mwh=purchased_mwh, total_cost=total_cost)


def run_bau_scenario(
    df: pd.DataFrame,
    load_mwh: pd.Series,
    solar_mwh: pd.Series,
    hedge_pct: float,
    hedge_price: float,
) -> ScenarioResult:
    """Apply a fixed-price hedge to a share of net load and buy the rest at DAM."""
    hedge_fraction = _normalize_hedge_fraction(hedge_pct)
    if not np.isfinite(hedge_price):
        raise ValueError("hedge_price must be finite")
    if hedge_price < 0:
        raise ValueError("hedge_price must be non-negative")

    index, prices, load = _prepare_market_inputs(df=df, load_mwh=load_mwh)
    solar = _align_hourly_series(solar_mwh, index=index, name="solar_mwh")

    net_load = (load - solar).clip(lower=0.0)
    hedged_mwh = net_load * hedge_fraction
    market_mwh = net_load - hedged_mwh
    total_cost = float((hedged_mwh * float(hedge_price) + market_mwh * prices).sum())

    return _build_result(load_mwh=load, purchased_mwh=net_load, total_cost=total_cost)


def run_assets_scenario(
    df: pd.DataFrame,
    load_mwh: pd.Series,
    solar_mwh: pd.Series,
    hedge_pct: float,
    hedge_price: float,
    battery_mwh: float,
    battery_mw: float,
    min_soc: float,
    max_soc: float,
    round_trip_efficiency: float,
    battery_capex_per_kwh: float,
    battery_opex_annual: float,
    asset_life_years: int,
) -> ScenarioResult:
    """Run the solar-plus-battery case with simple deterministic battery economics.

    The battery financial metrics annualize modeled-horizon savings and charging costs
    using the scenario length and the hours in the timestamps' calendar year.
    """
    hedge_fraction = _normalize_hedge_fraction(hedge_pct)
    if not np.isfinite(hedge_price):
        raise ValueError("hedge_price must be finite")
    if hedge_price < 0:
        raise ValueError("hedge_price must be non-negative")

    index, prices, load = _prepare_market_inputs(df=df, load_mwh=load_mwh)
    solar = _align_hourly_series(solar_mwh, index=index, name="solar_mwh")
    net_load = (load - solar).clip(lower=0.0)

    dispatch = optimize_battery_dispatch(
        prices=prices,
        load_mwh=net_load,
        battery_mwh=battery_mwh,
        battery_mw=battery_mw,
        min_soc=min_soc,
        max_soc=max_soc,
        round_trip_efficiency=round_trip_efficiency,
    )

    battery_served_load = dispatch.discharge_mwh.clip(lower=0.0, upper=net_load)
    charging_mwh = dispatch.charge_mwh.clip(lower=0.0)
    grid_served_load = (net_load - battery_served_load).clip(lower=0.0)
    hedged_load_mwh = grid_served_load * hedge_fraction
    market_load_mwh = grid_served_load - hedged_load_mwh
    market_purchase_mwh = market_load_mwh + charging_mwh

    total_cost = float((hedged_load_mwh * float(hedge_price) + market_purchase_mwh * prices).sum())
    modeled_avoided_grid_cost = float(
        (battery_served_load * ((1.0 - hedge_fraction) * prices + hedge_fraction * float(hedge_price))).sum()
    )
    modeled_charging_cost = float((charging_mwh * prices).sum())
    battery_metrics = build_battery_financial_metrics(
        battery_served_load_mwh=float(battery_served_load.sum()),
        charging_energy_mwh=float(charging_mwh.sum()),
        modeled_avoided_grid_cost=modeled_avoided_grid_cost,
        modeled_charging_cost=modeled_charging_cost,
        modeled_hours=len(index),
        hours_in_year=_hours_in_year(index),
        battery_mwh=battery_mwh,
        battery_capex_per_kwh=battery_capex_per_kwh,
        battery_opex_annual=battery_opex_annual,
        asset_life_years=asset_life_years,
    )

    return replace(
        _build_result(
            load_mwh=load,
            purchased_mwh=dispatch.grid_purchases_mwh,
            total_cost=total_cost,
        ),
        battery_metrics=battery_metrics,
    )


def apply_baseline_deltas(result: ScenarioResult, baseline: ScenarioResult) -> ScenarioResult:
    """Return a scenario result annotated with deltas versus a baseline."""
    return replace(
        result,
        cost_delta_vs_baseline=result.total_cost - baseline.total_cost,
        emissions_delta_vs_baseline=result.total_emissions_tons - baseline.total_emissions_tons,
    )


def _build_result(load_mwh: pd.Series, purchased_mwh: pd.Series, total_cost: float) -> ScenarioResult:
    total_consumption_mwh = float(load_mwh.sum())
    total_emissions_tons = float(calculate_grid_emissions(purchased_mwh).sum())
    average_cost = total_cost / total_consumption_mwh if total_consumption_mwh else 0.0

    return ScenarioResult(
        total_cost=total_cost,
        average_cost=average_cost,
        total_consumption_mwh=total_consumption_mwh,
        total_emissions_tons=total_emissions_tons,
    )


def _prepare_market_inputs(
    df: pd.DataFrame,
    load_mwh: pd.Series,
) -> tuple[pd.DatetimeIndex, pd.Series, pd.Series]:
    """Build aligned hourly market inputs for scenario calculations."""
    index = _build_timestamp_index(df)
    prices = _build_price_series(df, index=index)
    load = _align_hourly_series(load_mwh, index=index, name="load_mwh")
    return index, prices, load


def _build_timestamp_index(df: pd.DataFrame) -> pd.DatetimeIndex:
    if TIMESTAMP_COLUMN not in df.columns:
        raise ValueError(f"df must include '{TIMESTAMP_COLUMN}'")
    if DAM_PRICE_COLUMN not in df.columns:
        raise ValueError(f"df must include '{DAM_PRICE_COLUMN}'")

    index = pd.DatetimeIndex(df[TIMESTAMP_COLUMN])
    if len(index) != len(df):
        raise ValueError("df timestamp length mismatch")
    if not index.is_unique:
        raise ValueError("df timestamps must be unique")

    return index


def _build_price_series(df: pd.DataFrame, index: pd.DatetimeIndex) -> pd.Series:
    prices = pd.Series(df[DAM_PRICE_COLUMN].to_numpy(), index=index, dtype=float, name=DAM_PRICE_COLUMN)
    if not np.isfinite(prices).all():
        raise ValueError(f"{DAM_PRICE_COLUMN} must contain only finite values")

    return prices


def _normalize_hedge_fraction(hedge_pct: float) -> float:
    if 0 <= hedge_pct <= 100:
        return float(hedge_pct) / 100.0

    raise ValueError("hedge_pct must be between 0 and 100")


def _align_hourly_series(series: pd.Series, index: pd.DatetimeIndex, name: str) -> pd.Series:
    aligned = pd.Series(series, dtype=float)

    if len(aligned) != len(index):
        raise ValueError(f"{name} must match df length")
    if not aligned.index.equals(index):
        raise ValueError(f"{name} index must match df timestamps")
    if not np.isfinite(aligned).all():
        raise ValueError(f"{name} must contain only finite values")
    if (aligned < 0).any():
        raise ValueError(f"{name} must be non-negative")

    aligned.name = name
    return aligned


def _hours_in_year(index: pd.DatetimeIndex) -> int:
    year = int(index[0].year)
    return 8784 if pd.Timestamp(year=year, month=12, day=31).is_leap_year else 8760
