from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(slots=True)
class BatteryFinancialMetrics:
    battery_served_load_mwh: float
    charging_energy_mwh: float
    annual_avoided_grid_cost: float
    annual_charging_cost: float
    annual_opex: float
    capex: float
    annual_net_value: float
    cumulative_profit: float
    breakeven_year: int | None


def build_battery_financial_metrics(
    *,
    battery_served_load_mwh: float,
    charging_energy_mwh: float,
    modeled_avoided_grid_cost: float,
    modeled_charging_cost: float,
    modeled_hours: int,
    hours_in_year: int,
    battery_mwh: float,
    battery_capex_per_kwh: float,
    battery_opex_annual: float,
    asset_life_years: int,
) -> BatteryFinancialMetrics:
    _validate_non_negative_finite(battery_served_load_mwh, name="battery_served_load_mwh")
    _validate_non_negative_finite(charging_energy_mwh, name="charging_energy_mwh")
    modeled_avoided_grid_cost_value = _validate_non_negative_finite(
        modeled_avoided_grid_cost,
        name="modeled_avoided_grid_cost",
    )
    modeled_charging_cost_value = _validate_non_negative_finite(
        modeled_charging_cost,
        name="modeled_charging_cost",
    )
    modeled_hours_value = _validate_positive_int(modeled_hours, name="modeled_hours")
    hours_in_year_value = _validate_positive_int(hours_in_year, name="hours_in_year")
    battery_mwh_value = _validate_non_negative_finite(battery_mwh, name="battery_mwh")
    battery_capex_per_kwh_value = _validate_non_negative_finite(
        battery_capex_per_kwh,
        name="battery_capex_per_kwh",
    )
    battery_opex_annual_value = _validate_non_negative_finite(
        battery_opex_annual,
        name="battery_opex_annual",
    )
    asset_life_years_value = int(asset_life_years)
    if asset_life_years_value <= 0:
        raise ValueError("asset_life_years must be positive")

    annualization_factor = hours_in_year_value / modeled_hours_value
    annual_avoided_grid_cost = modeled_avoided_grid_cost_value * annualization_factor
    annual_charging_cost = modeled_charging_cost_value * annualization_factor
    capex = battery_mwh_value * 1000.0 * battery_capex_per_kwh_value
    annual_opex = battery_opex_annual_value
    annual_net_value = annual_avoided_grid_cost - annual_charging_cost - annual_opex
    cumulative_profit = annual_net_value * asset_life_years_value - capex
    breakeven_year = _calculate_breakeven_year(
        capex=capex,
        annual_net_value=annual_net_value,
        asset_life_years=asset_life_years_value,
    )

    return BatteryFinancialMetrics(
        battery_served_load_mwh=float(battery_served_load_mwh),
        charging_energy_mwh=float(charging_energy_mwh),
        annual_avoided_grid_cost=annual_avoided_grid_cost,
        annual_charging_cost=annual_charging_cost,
        annual_opex=annual_opex,
        capex=capex,
        annual_net_value=annual_net_value,
        cumulative_profit=cumulative_profit,
        breakeven_year=breakeven_year,
    )


def _validate_non_negative_finite(value: float, name: str) -> float:
    scalar = float(value)
    if not math.isfinite(scalar):
        raise ValueError(f"{name} must be finite")
    if scalar < 0:
        raise ValueError(f"{name} must be non-negative")
    return scalar


def _validate_positive_int(value: int, name: str) -> int:
    integer = int(value)
    if integer <= 0:
        raise ValueError(f"{name} must be positive")
    return integer


def _calculate_breakeven_year(capex: float, annual_net_value: float, asset_life_years: int) -> int | None:
    if capex == 0:
        return 0
    if annual_net_value <= 0:
        return None

    breakeven_year = math.ceil(capex / annual_net_value)
    if breakeven_year > asset_life_years:
        return None

    return breakeven_year
