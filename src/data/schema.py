"""Schema definitions for bundled hourly ERCOT data."""

TIMESTAMP_COLUMN = "timestamp"
NODE_COLUMN = "node"
DAM_PRICE_COLUMN = "dam_price"
RT_PRICE_COLUMN = "rt_price"
YEAR_COLUMN = "year"
MONTH_COLUMN = "month"
DAY_COLUMN = "day"
HOUR_COLUMN = "hour"

SUPPORTED_NODES = ("Houston", "North", "South", "West")

REQUIRED_HOURLY_COLUMNS = (
    TIMESTAMP_COLUMN,
    NODE_COLUMN,
    DAM_PRICE_COLUMN,
    RT_PRICE_COLUMN,
    YEAR_COLUMN,
    MONTH_COLUMN,
    DAY_COLUMN,
    HOUR_COLUMN,
)
