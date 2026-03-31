from __future__ import annotations

import math


def format_currency_metric(value: float, decimals: int = 2) -> str:
    """Return a dollar-formatted metric string."""
    return _format_prefixed_metric(value, prefix="$", decimals=decimals)


def format_percentage_metric(value: float, decimals: int = 1) -> str:
    """Return a percentage-formatted metric string."""
    numeric_value = _validate_numeric_metric(value)
    return f"{numeric_value:.{int(decimals)}f}%"


def format_number_metric(value: float, decimals: int = 0) -> str:
    """Return a plain numeric metric string with thousands separators."""
    numeric_value = _validate_numeric_metric(value)
    return f"{numeric_value:,.{int(decimals)}f}"


def _format_prefixed_metric(value: float, prefix: str, decimals: int) -> str:
    numeric_value = _validate_numeric_metric(value)
    sign = "-" if numeric_value < 0 else ""
    absolute_value = abs(numeric_value)
    return f"{sign}{prefix}{absolute_value:,.{int(decimals)}f}"


def _validate_numeric_metric(value: float) -> float:
    numeric_value = float(value)
    if not math.isfinite(numeric_value):
        raise ValueError("metric value must be finite")
    return numeric_value
