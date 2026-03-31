# ERCOT Energy Strategy Dashboard

## Overview

This dashboard is designed for large energy consumers — such as data centres, hospitals, and industrial facilities — who procure electricity in ERCOT. Most large corporates hedge a significant portion of their energy needs in advance for budget certainty and rarely participate in the spot market. This tool helps them answer two questions: **how much could I save by reducing my hedge ratio?** and **what is the right hedge price to actually beat the market?**

The analysis runs hourly across a full study year using real ERCOT historical day-ahead (DAM) and real-time (RT) prices across four load zones: Houston, North, South, and West. Five normalised facility load profiles are included — data centre, large hospital, large office, large warehouse, and large hotel — alongside a flat baseline.

---

## Dashboard Sections

### 1. Net Load vs. Day-Ahead Prices

This scatter plot overlays the facility's net load (after any on-site solar generation) against the day-ahead price at each hour of the year. The purpose is to identify **hours where both grid net load and prices are simultaneously elevated**, which signals peak-risk exposure for a merchant buyer and potential opportunity for a hedged buyer.

Hours in the upper-right quadrant (high net load, high price) are the ones where a fixed hedge provides the most protection. Hours in the lower-left (low load, low price) are where over-hedging is most costly.

---

### 2. Hedging Outcome Scenarios

This is the core analytical chart. It compares three procurement strategies as a function of the assumed hedge price:

- **Pure Hedge (`BAU`):** All energy is purchased at a fixed forward price. Total cost is flat — it does not depend on market outcomes.
- **Fully Merchant (DAM / RT):** All energy is purchased at hourly day-ahead or real-time market prices. Total cost is fixed relative to the hedge price axis.
- **Hedge + Battery Asset:** A portion of energy is hedged and a battery is dispatched to arbitrage the DAM/RT spread, reducing effective procurement cost.

The key logic is in the **slope of the hedged cost curve**:

- **Negative slope → you have beaten the market.** As the hedge price rises, the hedged portfolio becomes more expensive than buying from the market, confirming the market was cheaper than the hedge.
- **Positive slope → you have not beaten the market.** As the hedge price rises, the hedged portfolio remains cheaper than the market, meaning the hedge was worth paying for.
- **The crossover point** (where the hedged cost line intersects the merchant cost line) gives the **break-even hedge price** — the maximum you should pay for a forward contract to still come out ahead versus full market exposure.

Adding a battery asset shifts the hedged cost curve downward, lowering the break-even hedge price and widening the range of hedge prices at which the combined strategy wins.

---

### 3. DA / RT Spread Analysis

This chart shows the hourly spread between the day-ahead price and the real-time price (`DAM − RT`) across the study period, displayed as a distribution with key percentile markers (65th and 95th).

The logic is straightforward: **the wider and more persistent the spread, the greater the arbitrage opportunity**, with or without a physical battery asset.

- A wide **95th-percentile spread** indicates that extreme price divergences occur regularly — high value for a battery that can charge cheap and discharge expensive.
- A wide **65th-percentile spread** indicates that the opportunity is not limited to outlier hours but is present across a broad portion of the dispatch year, making the investment case more robust.
- A narrow spread distribution across both percentiles suggests a tight, efficient market with limited arbitrage value.

This section helps size the battery and set return expectations before running the full LP optimisation.

## Data Sources

### ERCOT prices

Bundled file:

- `data/processed/ercot_hourly_prices.parquet`

Source products:

- ERCOT historical DAM load zone and hub prices
- ERCOT historical RTM load zone and hub prices
- ERCOT current DAM settlement point prices
- ERCOT current RT settlement point prices

Notes:

- RT prices are filtered to `Settlement Point Type == LZ`
- RT 15-minute prices are averaged to hourly values
- Historical data runs from `2023-01-01 00:00` through `2026-03-08 23:00`
- DST duplicate local hours are averaged and spring gaps are interpolated to maintain a continuous hourly series

### Facility load profiles

Bundled file:

- `data/processed/reference_load_profiles.parquet`

Source datasets:

- DOE / NREL Houston commercial reference-building profiles
- NREL RSF measured data for the data-center profile

Notes:

- Profiles are normalized hourly fractions that sum to `1.0`
- Commercial profiles are resampled to hourly and averaged into a canonical `8760`-hour shape

## Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```
## Run The App

```bash
.venv/bin/python -m streamlit run streamlit_app.py
```
## Implementation Notes

- The exact battery optimizer is a mixed-integer formulation in `src/models/battery_lp.py`.
- A full-year MILP solve is too slow for an interactive dashboard, so the Streamlit app uses a daily rolling MILP wrapper in `src/dashboard.py`.

