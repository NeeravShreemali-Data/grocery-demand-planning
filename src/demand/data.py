"""Weekly tables as arrays: one row per series, one column per week (column 0 is week 1)."""
from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd

from .config import DB_PATH, N_WEEKS


@dataclass
class Data:
    units: np.ndarray            # NaN before the item was on sale
    price: np.ndarray            # known for every week the item is on sale
    zero_days: np.ndarray        # zero-sales days at the end of each week, counted backwards from Friday
    series: pd.DataFrame
    weeks: pd.DataFrame


def _grid(df, col, n):
    out = np.full((n, N_WEEKS), np.nan, np.float32)
    out[df.series_id.to_numpy(), df.week.to_numpy() - 1] = df[col].to_numpy()
    return out


def load(path=DB_PATH) -> Data:
    con = duckdb.connect(str(path), read_only=True)
    series = con.execute("SELECT * FROM dim_series ORDER BY series_id").df()
    f = con.execute("SELECT series_id, week, units, price FROM fct_week").df()
    z = con.execute("""SELECT series_id, week, 7 - COALESCE(MAX(CASE WHEN units > 0 THEN (d - 1) % 7 + 1 END), 0) AS zero_days
                       FROM stg_daily WHERE week <= ? GROUP BY series_id, week""", [N_WEEKS]).df()
    weeks = con.execute("SELECT * FROM dim_week ORDER BY week").df()
    n = len(series)
    return Data(_grid(f, "units", n), _grid(f, "price", n), _grid(z, "zero_days", n), series, weeks)
