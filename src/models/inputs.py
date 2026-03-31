from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(slots=True)
class UserInputs:
    annual_consumption_mwh: float
    hedge_percentage: float
    hedge_price: float
    solar_capacity_mw: float
    battery_energy_capacity_mwh: float
    battery_power_rating_mw: float
    battery_efficiency: float
    battery_min_soc: float
    battery_max_soc: float
    battery_capex_per_kwh: float
    battery_opex_annual: float
    battery_life_years: int

    def __post_init__(self) -> None:
        numeric_fields = {
            "annual_consumption_mwh": self.annual_consumption_mwh,
            "hedge_percentage": self.hedge_percentage,
            "hedge_price": self.hedge_price,
            "solar_capacity_mw": self.solar_capacity_mw,
            "battery_energy_capacity_mwh": self.battery_energy_capacity_mwh,
            "battery_power_rating_mw": self.battery_power_rating_mw,
            "battery_efficiency": self.battery_efficiency,
            "battery_min_soc": self.battery_min_soc,
            "battery_max_soc": self.battery_max_soc,
            "battery_capex_per_kwh": self.battery_capex_per_kwh,
            "battery_opex_annual": self.battery_opex_annual,
            "battery_life_years": self.battery_life_years,
        }
        for field_name, value in numeric_fields.items():
            if not math.isfinite(float(value)):
                raise ValueError(f"{field_name} must be finite")

        if self.annual_consumption_mwh < 0:
            raise ValueError("annual consumption must be non-negative")

        if not 0 <= self.hedge_percentage <= 100:
            raise ValueError("hedge percentage must be between 0 and 100")

        if self.hedge_price < 0:
            raise ValueError("hedge price must be non-negative")

        if not 0 < self.battery_efficiency <= 1:
            raise ValueError("battery efficiency must be between 0 and 1")

        if not 0 <= self.battery_min_soc <= 1:
            raise ValueError("battery_min_soc must be between 0 and 1")

        if not 0 <= self.battery_max_soc <= 1:
            raise ValueError("battery_max_soc must be between 0 and 1")

        if self.battery_min_soc > self.battery_max_soc:
            raise ValueError("battery_min_soc cannot exceed battery_max_soc")

        if self.battery_life_years <= 0:
            raise ValueError("battery_life_years must be positive")

        non_negative_fields = {
            "hedge_price": self.hedge_price,
            "solar_capacity_mw": self.solar_capacity_mw,
            "battery_energy_capacity_mwh": self.battery_energy_capacity_mwh,
            "battery_power_rating_mw": self.battery_power_rating_mw,
            "battery_capex_per_kwh": self.battery_capex_per_kwh,
            "battery_opex_annual": self.battery_opex_annual,
        }
        for field_name, value in non_negative_fields.items():
            if value < 0:
                raise ValueError(f"{field_name} must be non-negative")
