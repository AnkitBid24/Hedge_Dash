from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .data.coverage import summarize_hourly_coverage
from .data.loaders import filter_hourly_data, load_hourly_data
from .data.reference_profiles import (
    HOUR_OF_YEAR_COLUMN,
    NORMALIZED_LOAD_COLUMN,
    PROFILE_ID_COLUMN,
    PROFILE_NAME_COLUMN,
    load_reference_profiles,
)
from .models.analytics import compute_daily_spreads, compute_load_weighted_price_percentiles
from .models.battery_lp import BatteryDispatchResult, optimize_battery_dispatch
from .models.emissions import calculate_grid_emissions
from .models.finance import build_battery_financial_metrics
from .models.inputs import UserInputs
from .models.load_profile import build_flat_load_profile, build_shaped_load_profile
from .models.risk import compute_cvar, simulate_battery_profit_distribution
from .models.scenarios import (
    ScenarioResult,
    apply_baseline_deltas,
    run_bau_scenario,
    run_merchant_scenario,
)
from .models.solar import build_solar_profile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MARKET_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "ercot_hourly_prices.parquet"
DEFAULT_REFERENCE_PROFILE_PATH = PROJECT_ROOT / "data" / "processed" / "reference_load_profiles.parquet"


@dataclass(slots=True)
class DashboardRun:
    market_data: pd.DataFrame
    coverage: dict[str, int | float | str]
    load_mwh: pd.Series
    solar_mwh: pd.Series
    net_load_mwh: pd.Series
    merchant_result: ScenarioResult
    bau_result: ScenarioResult
    assets_result: ScenarioResult
    battery_dispatch: BatteryDispatchResult
    hedge_sweep: pd.DataFrame
    daily_spreads: pd.DataFrame
    hedge_percentiles: dict[str, float]
    breakeven_hedge_price: float
    cumulative_profit: pd.DataFrame
    simulated_profits: np.ndarray
    cvar_95: float


def load_market_dataset(path: str | Path = DEFAULT_MARKET_DATA_PATH) -> pd.DataFrame:
    return load_hourly_data(path)


def load_reference_profile_dataset(path: str | Path = DEFAULT_REFERENCE_PROFILE_PATH) -> pd.DataFrame:
    return load_reference_profiles(path)


def available_years(df: pd.DataFrame) -> list[int]:
    return sorted({int(year) for year in df["year"].tolist()})


def available_profile_options(profiles_df: pd.DataFrame) -> list[tuple[str, str]]:
    options = (
        profiles_df.loc[:, [PROFILE_ID_COLUMN, PROFILE_NAME_COLUMN]]
        .drop_duplicates()
        .sort_values(PROFILE_NAME_COLUMN, kind="stable")
    )
    return list(options.itertuples(index=False, name=None))


def _get_reference_profile_rows(profiles_df: pd.DataFrame, *, profile_id: str) -> pd.DataFrame:
    profile = (
        profiles_df.loc[profiles_df[PROFILE_ID_COLUMN].eq(profile_id)]
        .sort_values(HOUR_OF_YEAR_COLUMN, kind="stable")
        .reset_index(drop=True)
    )
    if profile.empty:
        raise ValueError(f"Unknown load profile: {profile_id}")
    return profile


def build_load_profile_from_reference(
    index: pd.DatetimeIndex,
    *,
    annual_mwh: float,
    profile_id: str,
    profiles_df: pd.DataFrame,
) -> pd.Series:
    if profile_id == "flat":
        return build_flat_load_profile(index=index, annual_mwh=annual_mwh)

    shape = _get_reference_profile_rows(profiles_df, profile_id=profile_id)[NORMALIZED_LOAD_COLUMN]
    return build_shaped_load_profile(index=index, annual_mwh=annual_mwh, normalized_shape=shape)


def run_dashboard_analysis(
    market_df: pd.DataFrame,
    reference_profiles_df: pd.DataFrame,
    *,
    node: str,
    year: int,
    load_profile_id: str,
    user_inputs: UserInputs,
    risk_volatility_scale: float,
    risk_trials: int,
    hedge_sweep_steps: int = 11,
) -> DashboardRun:
    year_df = filter_hourly_data(market_df, node=node, year=year)
    if year_df.empty:
        raise ValueError(f"No market data available for {node} in {year}")

    index = pd.DatetimeIndex(year_df["timestamp"])
    load_mwh = build_load_profile_from_reference(
        index,
        annual_mwh=user_inputs.annual_consumption_mwh,
        profile_id=load_profile_id,
        profiles_df=reference_profiles_df,
    )
    solar_mwh = build_solar_profile(index=index, node=node, solar_capacity_mw=user_inputs.solar_capacity_mw)
    net_load_mwh = (load_mwh - solar_mwh).clip(lower=0.0)

    merchant_result = run_merchant_scenario(year_df, load_mwh=load_mwh)
    bau_baseline = run_bau_scenario(
        year_df,
        load_mwh=load_mwh,
        solar_mwh=solar_mwh,
        hedge_pct=user_inputs.hedge_percentage,
        hedge_price=user_inputs.hedge_price,
    )
    assets_result, dispatch = run_assets_scenario_chunked(
        year_df,
        load_mwh=load_mwh,
        solar_mwh=solar_mwh,
        hedge_pct=user_inputs.hedge_percentage,
        hedge_price=user_inputs.hedge_price,
        battery_mwh=user_inputs.battery_energy_capacity_mwh,
        battery_mw=user_inputs.battery_power_rating_mw,
        min_soc=user_inputs.battery_min_soc,
        max_soc=user_inputs.battery_max_soc,
        round_trip_efficiency=user_inputs.battery_efficiency,
        battery_capex_per_kwh=user_inputs.battery_capex_per_kwh,
        battery_opex_annual=user_inputs.battery_opex_annual,
        asset_life_years=user_inputs.battery_life_years,
    )

    merchant_result = apply_baseline_deltas(merchant_result, baseline=bau_baseline)
    bau_result = apply_baseline_deltas(bau_baseline, baseline=bau_baseline)
    assets_result = apply_baseline_deltas(assets_result, baseline=bau_baseline)

    hedge_sweep = build_hedge_sweep(
        year_df=year_df,
        load_mwh=load_mwh,
        solar_mwh=solar_mwh,
        hedge_price=user_inputs.hedge_price,
        steps=hedge_sweep_steps,
    )
    daily_spreads = compute_daily_spreads(year_df)
    if float(net_load_mwh.sum()) > 0.0:
        hedge_percentiles = compute_load_weighted_price_percentiles(
            prices=year_df["dam_price"],
            net_load_mwh=net_load_mwh,
        )
    else:
        hedge_percentiles = {"p65": 0.0, "p95": 0.0}
    breakeven_hedge_price = compute_breakeven_hedge_price(
        year_df=year_df,
        load_mwh=load_mwh,
        solar_mwh=solar_mwh,
    )
    cumulative_profit = build_cumulative_profit_frame(
        annual_net_value=assets_result.battery_metrics.annual_net_value
        if assets_result.battery_metrics is not None
        else 0.0,
        capex=assets_result.battery_metrics.capex if assets_result.battery_metrics is not None else 0.0,
        asset_life_years=user_inputs.battery_life_years,
    )
    simulated_profits = simulate_battery_profit_distribution(
        base_profit=assets_result.battery_metrics.annual_net_value
        if assets_result.battery_metrics is not None
        else 0.0,
        volatility_scale=risk_volatility_scale,
        n_trials=risk_trials,
        random_seed=42,
    )
    cvar_95 = compute_cvar(simulated_profits, alpha=0.95)

    return DashboardRun(
        market_data=year_df,
        coverage=summarize_hourly_coverage(market_df, node=node, year=year),
        load_mwh=load_mwh,
        solar_mwh=solar_mwh,
        net_load_mwh=net_load_mwh,
        merchant_result=merchant_result,
        bau_result=bau_result,
        assets_result=assets_result,
        battery_dispatch=dispatch,
        hedge_sweep=hedge_sweep,
        daily_spreads=daily_spreads,
        hedge_percentiles=hedge_percentiles,
        breakeven_hedge_price=breakeven_hedge_price,
        cumulative_profit=cumulative_profit,
        simulated_profits=simulated_profits,
        cvar_95=cvar_95,
    )


def run_assets_scenario_chunked(
    df: pd.DataFrame,
    *,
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
    chunk_hours: int = 24,
) -> tuple[ScenarioResult, BatteryDispatchResult]:
    index = pd.DatetimeIndex(df["timestamp"])
    prices = pd.Series(df["dam_price"].to_numpy(dtype=float), index=index, dtype=float, name="dam_price")
    load = pd.Series(load_mwh, index=index, dtype=float, name="load_mwh")
    solar = pd.Series(solar_mwh, index=index, dtype=float, name="solar_mwh")
    net_load = (load - solar).clip(lower=0.0)

    if battery_mwh <= 0.0 or battery_mw <= 0.0:
        zero_series = pd.Series(0.0, index=index, dtype=float)
        dispatch = BatteryDispatchResult(
            charge_mwh=zero_series.rename("charge_mwh"),
            discharge_mwh=zero_series.rename("discharge_mwh"),
            state_of_charge_mwh=(zero_series + battery_mwh * min_soc).rename("state_of_charge_mwh"),
            grid_purchases_mwh=net_load.rename("grid_purchases_mwh"),
            total_cost=float((net_load * prices).sum()),
        )
    else:
        dispatch = optimize_battery_dispatch_chunked(
            prices=prices,
            load_mwh=net_load,
            battery_mwh=battery_mwh,
            battery_mw=battery_mw,
            min_soc=min_soc,
            max_soc=max_soc,
            round_trip_efficiency=round_trip_efficiency,
            chunk_hours=chunk_hours,
        )

    hedge_fraction = float(hedge_pct) / 100.0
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
        hours_in_year=8784 if pd.Timestamp(year=year_from_index(index), month=12, day=31).is_leap_year else 8760,
        battery_mwh=battery_mwh,
        battery_capex_per_kwh=battery_capex_per_kwh,
        battery_opex_annual=battery_opex_annual,
        asset_life_years=asset_life_years,
    )

    total_consumption_mwh = float(load.sum())
    total_emissions_tons = float(calculate_grid_emissions(dispatch.grid_purchases_mwh).sum())
    result = ScenarioResult(
        total_cost=total_cost,
        average_cost=total_cost / total_consumption_mwh if total_consumption_mwh else 0.0,
        total_consumption_mwh=total_consumption_mwh,
        total_emissions_tons=total_emissions_tons,
        battery_metrics=battery_metrics,
    )
    return result, dispatch


def optimize_battery_dispatch_chunked(
    *,
    prices: pd.Series,
    load_mwh: pd.Series,
    battery_mwh: float,
    battery_mw: float,
    min_soc: float,
    max_soc: float,
    round_trip_efficiency: float,
    chunk_hours: int = 24,
    lookahead_hours: int | None = None,
) -> BatteryDispatchResult:
    if chunk_hours <= 0:
        raise ValueError("chunk_hours must be positive")
    if lookahead_hours is None:
        lookahead_hours = chunk_hours * 2
    if lookahead_hours < chunk_hours:
        raise ValueError("lookahead_hours must be at least chunk_hours")

    charge_parts: list[pd.Series] = []
    discharge_parts: list[pd.Series] = []
    soc_parts: list[pd.Series] = []
    grid_parts: list[pd.Series] = []
    current_soc = float(battery_mwh) * float(min_soc)

    for start in range(0, len(load_mwh), chunk_hours):
        window_stop = min(start + lookahead_hours, len(load_mwh))
        apply_stop = min(start + chunk_hours, len(load_mwh))
        price_window = prices.iloc[start:window_stop]
        load_window = load_mwh.iloc[start:window_stop]
        window_result = optimize_battery_dispatch(
            prices=price_window,
            load_mwh=load_window,
            battery_mwh=battery_mwh,
            battery_mw=battery_mw,
            min_soc=min_soc,
            max_soc=max_soc,
            round_trip_efficiency=round_trip_efficiency,
            initial_soc_mwh=current_soc,
            terminal_soc_mwh=float(battery_mwh) * float(min_soc) if window_stop == len(load_mwh) else None,
            enforce_terminal_soc=window_stop == len(load_mwh),
        )
        apply_hours = apply_stop - start
        charge_parts.append(window_result.charge_mwh.iloc[:apply_hours])
        discharge_parts.append(window_result.discharge_mwh.iloc[:apply_hours])
        soc_parts.append(window_result.state_of_charge_mwh.iloc[:apply_hours])
        grid_parts.append(window_result.grid_purchases_mwh.iloc[:apply_hours])
        current_soc = float(window_result.state_of_charge_mwh.iloc[apply_hours - 1])

    charge = pd.concat(charge_parts).sort_index()
    discharge = pd.concat(discharge_parts).sort_index()
    state_of_charge = pd.concat(soc_parts).sort_index()
    grid_purchases = pd.concat(grid_parts).sort_index()
    return BatteryDispatchResult(
        charge_mwh=charge,
        discharge_mwh=discharge,
        state_of_charge_mwh=state_of_charge,
        grid_purchases_mwh=grid_purchases,
        total_cost=float((grid_purchases * prices).sum()),
    )


def build_hedge_sweep(
    *,
    year_df: pd.DataFrame,
    load_mwh: pd.Series,
    solar_mwh: pd.Series,
    hedge_price: float,
    steps: int,
) -> pd.DataFrame:
    hedge_values = np.linspace(0.0, 100.0, num=max(2, int(steps)))
    rows: list[dict[str, float | str]] = []
    for hedge_pct in hedge_values:
        result = run_bau_scenario(
            year_df,
            load_mwh=load_mwh,
            solar_mwh=solar_mwh,
            hedge_pct=float(hedge_pct),
            hedge_price=hedge_price,
        )
        rows.append(
            {
                "hedge_pct": float(hedge_pct),
                "total_cost": result.total_cost,
                "average_cost": result.average_cost,
                "label": f"{hedge_pct:.0f}%",
            }
        )

    return pd.DataFrame(rows)


def build_cumulative_profit_frame(
    *,
    annual_net_value: float,
    capex: float,
    asset_life_years: int,
) -> pd.DataFrame:
    years = list(range(0, int(asset_life_years) + 1))
    cumulative_profit = [-float(capex)]
    for year in years[1:]:
        cumulative_profit.append(float(year) * float(annual_net_value) - float(capex))

    return pd.DataFrame({"year": years, "cumulative_profit": cumulative_profit})


def build_scenario_summary_frame(run: DashboardRun) -> pd.DataFrame:
    rows = []
    for label, result in (
        ("BAU", run.bau_result),
        ("Fully Merchant", run.merchant_result),
        ("Hedge + Assets", run.assets_result),
    ):
        rows.append(
            {
                "scenario": label,
                "total_bill_$": result.total_cost,
                "average_cost_$_per_mwh": result.average_cost,
                "consumption_mwh": result.total_consumption_mwh,
                "emissions_tons": result.total_emissions_tons,
                "delta_vs_bau_$": result.cost_delta_vs_baseline or 0.0,
                "delta_vs_bau_emissions_tons": result.emissions_delta_vs_baseline or 0.0,
            }
        )
    return pd.DataFrame(rows)


def compute_breakeven_hedge_price(
    *,
    year_df: pd.DataFrame,
    load_mwh: pd.Series,
    solar_mwh: pd.Series,
) -> float:
    """Find the hedge price at which 100% hedging matches full merchant cost."""
    index = pd.DatetimeIndex(year_df["timestamp"])
    prices = pd.Series(year_df["dam_price"].to_numpy(dtype=float), index=index, dtype=float)
    load = pd.Series(load_mwh, index=index, dtype=float)
    solar = pd.Series(solar_mwh, index=index, dtype=float)
    net_load = (load - solar).clip(lower=0.0)

    total_net_load = float(net_load.sum())
    if total_net_load <= 0.0:
        return 0.0

    merchant_cost = float((net_load * prices).sum())
    return merchant_cost / total_net_load


def build_net_load_scatter_frame(run: DashboardRun) -> pd.DataFrame:
    ts = pd.to_datetime(run.market_data["timestamp"])
    return pd.DataFrame(
        {
            "timestamp": ts,
            "net_load_mwh": run.net_load_mwh.to_numpy(),
            "dam_price": run.market_data["dam_price"].to_numpy(),
            "hour": ts.dt.hour,
        }
    )


def build_load_profile_preview(
    reference_profiles_df: pd.DataFrame,
    *,
    profile_id: str,
) -> pd.DataFrame:
    profile = _get_reference_profile_rows(reference_profiles_df, profile_id=profile_id).copy()
    preview = profile.copy()
    preview["timestamp"] = pd.date_range("2019-01-01", periods=len(preview), freq="h")
    return preview


def year_from_index(index: pd.DatetimeIndex) -> int:
    return int(index[0].year)
