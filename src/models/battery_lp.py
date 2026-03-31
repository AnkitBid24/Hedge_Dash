from __future__ import annotations

import importlib
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(slots=True)
class BatteryDispatchResult:
    charge_mwh: pd.Series
    discharge_mwh: pd.Series
    state_of_charge_mwh: pd.Series
    grid_purchases_mwh: pd.Series
    total_cost: float


def optimize_battery_dispatch(
    prices: pd.Series,
    load_mwh: pd.Series,
    battery_mwh: float,
    battery_mw: float,
    min_soc: float,
    max_soc: float,
    round_trip_efficiency: float,
    initial_soc_mwh: float | None = None,
    terminal_soc_mwh: float | None = None,
    enforce_terminal_soc: bool = True,
) -> BatteryDispatchResult:
    """Optimize hourly battery dispatch with a linear program."""
    load = _normalize_load(load_mwh)
    price_series = _normalize_prices(prices, index=load.index)
    battery_mwh = _validate_finite_scalar(battery_mwh, name="battery_mwh")
    battery_mw = _validate_finite_scalar(battery_mw, name="battery_mw")
    min_soc = _validate_finite_scalar(min_soc, name="min_soc")
    max_soc = _validate_finite_scalar(max_soc, name="max_soc")
    round_trip_efficiency = _validate_finite_scalar(
        round_trip_efficiency,
        name="round_trip_efficiency",
    )

    if battery_mwh <= 0:
        raise ValueError("battery_mwh must be positive")
    if battery_mw <= 0:
        raise ValueError("battery_mw must be positive")
    if not 0 <= min_soc <= 1:
        raise ValueError("min_soc must be between 0 and 1")
    if not 0 <= max_soc <= 1:
        raise ValueError("max_soc must be between 0 and 1")
    if min_soc > max_soc:
        raise ValueError("min_soc cannot exceed max_soc")
    if not 0 < round_trip_efficiency <= 1:
        raise ValueError("round_trip_efficiency must be between 0 and 1")

    periods = len(load)
    energy_min = float(battery_mwh) * float(min_soc)
    energy_max = float(battery_mwh) * float(max_soc)
    initial_soc = energy_min if initial_soc_mwh is None else _validate_finite_scalar(initial_soc_mwh, name="initial_soc_mwh")
    if not energy_min <= initial_soc <= energy_max:
        raise ValueError("initial_soc_mwh must be within battery SOC bounds")
    terminal_soc = initial_soc if enforce_terminal_soc else None
    if terminal_soc_mwh is not None:
        terminal_soc = _validate_finite_scalar(terminal_soc_mwh, name="terminal_soc_mwh")
        if not energy_min <= terminal_soc <= energy_max:
            raise ValueError("terminal_soc_mwh must be within battery SOC bounds")
    eta_charge = np.sqrt(float(round_trip_efficiency))
    eta_discharge = np.sqrt(float(round_trip_efficiency))

    charge_offset = 0
    discharge_offset = periods
    soc_offset = 2 * periods
    grid_offset = 3 * periods
    mode_offset = 4 * periods
    variable_count = 5 * periods

    objective = np.zeros(variable_count, dtype=float)
    objective[charge_offset:discharge_offset] = 1e-6
    objective[discharge_offset:soc_offset] = 1e-6
    objective[grid_offset:mode_offset] = price_series.to_numpy(dtype=float)
    objective[mode_offset:] = 0.0

    constraint_rows: list[np.ndarray] = []
    constraint_lower_bounds: list[float] = []
    constraint_upper_bounds: list[float] = []

    # Grid purchases must cover load plus charging demand after battery discharge.
    for hour in range(periods):
        row = np.zeros(variable_count, dtype=float)
        row[charge_offset + hour] = -1.0
        row[discharge_offset + hour] = 1.0
        row[grid_offset + hour] = 1.0
        constraint_rows.append(row)
        constraint_lower_bounds.append(float(load.iloc[hour]))
        constraint_upper_bounds.append(float(load.iloc[hour]))

    # SOC evolves from the prior hour; first hour starts at the minimum SOC.
    for hour in range(periods):
        row = np.zeros(variable_count, dtype=float)
        row[soc_offset + hour] = 1.0
        row[charge_offset + hour] = -eta_charge
        row[discharge_offset + hour] = 1.0 / eta_discharge

        if hour == 0:
            constraint_rows.append(row)
            constraint_lower_bounds.append(initial_soc)
            constraint_upper_bounds.append(initial_soc)
        else:
            row[soc_offset + hour - 1] = -1.0
            constraint_rows.append(row)
            constraint_lower_bounds.append(0.0)
            constraint_upper_bounds.append(0.0)

    # Optional terminal SOC prevents borrowing energy from outside the modeled horizon.
    if terminal_soc is not None:
        terminal_row = np.zeros(variable_count, dtype=float)
        terminal_row[soc_offset + periods - 1] = 1.0
        constraint_rows.append(terminal_row)
        constraint_lower_bounds.append(terminal_soc)
        constraint_upper_bounds.append(terminal_soc)

    # Binary operating mode prevents same-hour charge and discharge.
    for hour in range(periods):
        charge_mode_row = np.zeros(variable_count, dtype=float)
        charge_mode_row[charge_offset + hour] = 1.0
        charge_mode_row[mode_offset + hour] = -float(battery_mw)
        constraint_rows.append(charge_mode_row)
        constraint_lower_bounds.append(-np.inf)
        constraint_upper_bounds.append(0.0)

        discharge_mode_row = np.zeros(variable_count, dtype=float)
        discharge_mode_row[discharge_offset + hour] = 1.0
        discharge_mode_row[mode_offset + hour] = float(battery_mw)
        constraint_rows.append(discharge_mode_row)
        constraint_lower_bounds.append(-np.inf)
        constraint_upper_bounds.append(float(battery_mw))

    lower_bounds = np.zeros(variable_count, dtype=float)
    upper_bounds = np.full(variable_count, np.inf, dtype=float)
    upper_bounds[charge_offset:discharge_offset] = float(battery_mw)
    upper_bounds[discharge_offset:soc_offset] = float(battery_mw)
    lower_bounds[soc_offset:grid_offset] = energy_min
    upper_bounds[soc_offset:grid_offset] = energy_max
    upper_bounds[mode_offset:] = 1.0

    integrality = np.zeros(variable_count, dtype=int)
    integrality[mode_offset:] = 1

    solution = _solve_mixed_integer_program(
        objective=objective,
        constraint_rows=np.vstack(constraint_rows),
        constraint_lower_bounds=np.array(constraint_lower_bounds, dtype=float),
        constraint_upper_bounds=np.array(constraint_upper_bounds, dtype=float),
        lower_bounds=lower_bounds,
        upper_bounds=upper_bounds,
        integrality=integrality,
    )
    charge = pd.Series(
        solution[charge_offset:discharge_offset],
        index=load.index,
        dtype=float,
        name="charge_mwh",
    )
    discharge = pd.Series(
        solution[discharge_offset:soc_offset],
        index=load.index,
        dtype=float,
        name="discharge_mwh",
    )
    state_of_charge = pd.Series(
        solution[soc_offset:grid_offset],
        index=load.index,
        dtype=float,
        name="state_of_charge_mwh",
    )
    grid_purchases = pd.Series(
        solution[grid_offset:mode_offset],
        index=load.index,
        dtype=float,
        name="grid_purchases_mwh",
    )

    return BatteryDispatchResult(
        charge_mwh=charge,
        discharge_mwh=discharge,
        state_of_charge_mwh=state_of_charge,
        grid_purchases_mwh=grid_purchases,
        total_cost=float((grid_purchases * price_series).sum()),
    )


def _normalize_load(load_mwh: pd.Series) -> pd.Series:
    load = pd.Series(load_mwh, dtype=float)
    if load.empty:
        raise ValueError("load_mwh must not be empty")
    if not isinstance(load.index, pd.DatetimeIndex):
        raise ValueError("load_mwh index must be a DatetimeIndex")
    if not load.index.is_unique:
        raise ValueError("load_mwh index must be unique")
    if not load.index.is_monotonic_increasing:
        raise ValueError("load_mwh index must be monotonic increasing")
    if len(load.index) > 1:
        step_sizes = load.index.to_series().diff().iloc[1:]
        if not step_sizes.eq(pd.Timedelta(hours=1)).all():
            raise ValueError("load_mwh index must use hourly spacing")
    if not np.isfinite(load.to_numpy(dtype=float)).all():
        raise ValueError("load_mwh must contain only finite values")
    if (load < 0).any():
        raise ValueError("load_mwh must be non-negative")

    load.name = "load_mwh"
    return load


def _normalize_prices(prices: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    price_series = pd.Series(prices, dtype=float)
    if price_series.isna().any():
        raise ValueError("prices must not contain null values")
    if not np.isfinite(price_series.to_numpy(dtype=float)).all():
        raise ValueError("prices must contain only finite values")
    if isinstance(price_series.index, pd.DatetimeIndex):
        if not price_series.index.is_unique:
            raise ValueError("prices index must be unique")
        if len(price_series) != len(index):
            raise ValueError("prices index must match load_mwh index")

        aligned_prices = price_series.reindex(index)
        if aligned_prices.isna().any() or not price_series.index.isin(index).all():
            raise ValueError("prices index must match load_mwh index")

        aligned_prices = pd.Series(aligned_prices, index=index, dtype=float, name="dam_price")
        return aligned_prices

    if len(price_series) != len(index):
        raise ValueError("prices length must match load_mwh length")

    aligned_prices = pd.Series(price_series.to_numpy(), index=index, dtype=float, name="dam_price")
    return aligned_prices


def _solve_mixed_integer_program(
    objective: np.ndarray,
    constraint_rows: np.ndarray,
    constraint_lower_bounds: np.ndarray,
    constraint_upper_bounds: np.ndarray,
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    integrality: np.ndarray,
) -> np.ndarray:
    scipy_optimize = _optional_import("scipy.optimize")
    if scipy_optimize is not None and hasattr(scipy_optimize, "milp"):
        bounds = scipy_optimize.Bounds(lb=lower_bounds, ub=upper_bounds)
        constraints = scipy_optimize.LinearConstraint(
            A=constraint_rows,
            lb=constraint_lower_bounds,
            ub=constraint_upper_bounds,
        )
        result = scipy_optimize.milp(
            c=objective,
            integrality=integrality,
            bounds=bounds,
            constraints=constraints,
        )
        if not result.success:
            raise ValueError(f"battery dispatch optimization failed: {result.message}")
        return np.asarray(result.x, dtype=float)

    pulp = _optional_import("pulp")
    if pulp is not None:
        return _solve_with_pulp(
            objective=objective,
            constraint_rows=constraint_rows,
            constraint_lower_bounds=constraint_lower_bounds,
            constraint_upper_bounds=constraint_upper_bounds,
            lower_bounds=lower_bounds,
            upper_bounds=upper_bounds,
            integrality=integrality,
            pulp=pulp,
        )

    raise ModuleNotFoundError(
        "No supported MILP solver is installed. Install scipy or pulp in the active Python environment."
    )


def _solve_with_pulp(
    objective: np.ndarray,
    constraint_rows: np.ndarray,
    constraint_lower_bounds: np.ndarray,
    constraint_upper_bounds: np.ndarray,
    lower_bounds: np.ndarray,
    upper_bounds: np.ndarray,
    integrality: np.ndarray,
    pulp: object,
) -> np.ndarray:
    problem = pulp.LpProblem("battery_dispatch", pulp.LpMinimize)
    variables = []

    for idx, (lower, upper, variable_integrality) in enumerate(
        zip(lower_bounds, upper_bounds, integrality, strict=True)
    ):
        category = pulp.LpBinary if int(variable_integrality) else pulp.LpContinuous
        variable = pulp.LpVariable(
            f"x_{idx}",
            lowBound=float(lower),
            upBound=None if np.isinf(upper) else float(upper),
            cat=category,
        )
        variables.append(variable)

    problem += pulp.lpSum(float(cost) * variable for cost, variable in zip(objective, variables, strict=True))

    for row, lower, upper in zip(
        constraint_rows,
        constraint_lower_bounds,
        constraint_upper_bounds,
        strict=True,
    ):
        expression = pulp.lpSum(float(coef) * variable for coef, variable in zip(row, variables, strict=True))
        if np.isfinite(lower) and np.isfinite(upper) and lower == upper:
            problem += expression == float(lower)
        else:
            if np.isfinite(lower):
                problem += expression >= float(lower)
            if np.isfinite(upper):
                problem += expression <= float(upper)

    status = problem.solve(pulp.PULP_CBC_CMD(msg=False))
    if status != pulp.LpStatusOptimal:
        raise ValueError(f"battery dispatch optimization failed: {pulp.LpStatus[status]}")

    return np.array([float(variable.value()) for variable in variables], dtype=float)


def _optional_import(module_name: str) -> object | None:
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError:
        return None


def _validate_finite_scalar(value: float, name: str) -> float:
    scalar = float(value)
    if not np.isfinite(scalar):
        raise ValueError(f"{name} must be finite")
    return scalar
