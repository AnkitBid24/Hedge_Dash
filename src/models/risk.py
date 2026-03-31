from __future__ import annotations

import math

import numpy as np


def compute_cvar(profits, alpha: float = 0.95) -> float:
    """Return the mean of the worst profit outcomes in the lower tail."""
    alpha_value = _validate_finite_scalar(alpha, name="alpha")
    if not 0.0 < alpha_value < 1.0:
        raise ValueError("alpha must be between 0 and 1")

    profit_array = np.asarray(profits, dtype=float).reshape(-1)
    if profit_array.size == 0:
        raise ValueError("profits must not be empty")
    if not np.isfinite(profit_array).all():
        raise ValueError("profits must contain only finite values")

    tail_count = max(1, math.ceil(profit_array.size * (1.0 - alpha_value)))
    worst_tail = np.sort(profit_array)[:tail_count]
    return float(worst_tail.mean())


def simulate_battery_profit_distribution(
    base_profit: float,
    volatility_scale: float,
    n_trials: int,
    random_seed: int | None = None,
) -> np.ndarray:
    """Return simulated profit samples around a base profit estimate."""
    base_profit_value = _validate_finite_scalar(base_profit, name="base_profit")
    volatility_scale_value = _validate_finite_scalar(
        volatility_scale,
        name="volatility_scale",
    )
    if volatility_scale_value < 0.0:
        raise ValueError("volatility_scale must be non-negative")
    if isinstance(n_trials, bool) or not isinstance(n_trials, int):
        raise ValueError("n_trials must be a positive integer")
    if n_trials <= 0:
        raise ValueError("n_trials must be a positive integer")

    rng = np.random.default_rng(random_seed)
    standard_deviation = abs(base_profit_value) * volatility_scale_value
    return rng.normal(loc=base_profit_value, scale=standard_deviation, size=n_trials)


def _validate_finite_scalar(value: float, name: str) -> float:
    scalar = float(value)
    if not math.isfinite(scalar):
        raise ValueError(f"{name} must be finite")
    return scalar
