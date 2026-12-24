"""Loads the forecasts into DuckDB, runs the KPI and exception SQL, and tests whether acting on the list helps."""
import duckdb
import numpy as np
import pandas as pd

from .build_db import run_sql
from .config import DB_PATH, DEV, HORIZON, LIST_SIZE, N_WEEKS, OUT_DIR, TEST
from .data import load
from .inventory import load_forecasts

METHOD = "ml_mean"
FIRST_REVIEW = TEST[0] - 1                                   # week at whose end the first reviewed forecast is made


def forecast_table(d, forecasts) -> pd.DataFrame:
    first, parts = DEV[0] - 1, []
    n, k, _ = next(iter(forecasts.values())).shape
    for h in range(1, HORIZON + 1):
        origin = np.arange(first, first + k)
        ok = origin + h <= N_WEEKS
        o = origin[ok]
        # a forecast counts for the year its target falls in, and test forecasts must also be made at or after the split
        period = np.where((o + h <= DEV[1]), "dev", np.where(o >= FIRST_REVIEW, "test", "skip"))
        units, price = d.units[:, o + h - 1], d.price[:, o + h - 1]
        t = pd.DataFrame({"series_id": np.repeat(np.arange(n), len(o)), "origin": np.tile(o, n), "horizon": h, "target_week": np.tile(o + h, n),
                          "period": np.tile(period, n), "units": units.ravel(), "price": price.ravel(),
                          **{m: f[:, ok, h - 1].ravel() for m, f in forecasts.items()}})
        parts.append(t[(t.period != "skip") & t[list(forecasts)].notna().all(axis=1) & t.units.notna()])
    return pd.concat(parts, ignore_index=True).astype({"origin": "int16", "horizon": "int8", "target_week": "int16", "series_id": "int32"})


def override_test(con) -> pd.DataFrame:
    """Take the exceptions flagged at one review and correct the next 4 weeks by their recent bias. Does it help?"""
    q = f"""
    WITH flagged AS (
        SELECT review, series_id, reason, LEAST(GREATEST(1 / NULLIF(1 + bias_8w, 0), .5), 2) AS factor
        FROM rpt_review WHERE rank_in_category <= {LIST_SIZE} AND bias_8w IS NOT NULL)
    SELECT x.reason, COUNT(DISTINCT (x.series_id, x.review)) AS items, SUM(f.units) AS units,
           SUM(ABS(f.{METHOD} - f.units)) / SUM(f.units) AS wmape_before, SUM(ABS(f.{METHOD} * factor - f.units)) / SUM(f.units) AS wmape_after,
           SUM(f.{METHOD} - f.units) / SUM(f.units) AS bias_before, SUM(f.{METHOD} * factor - f.units) / SUM(f.units) AS bias_after
    FROM flagged x JOIN fct_forecast f ON f.series_id = x.series_id AND f.origin = {FIRST_REVIEW} + 4 * x.review AND f.period = 'test'
    GROUP BY GROUPING SETS ((x.reason), ()) ORDER BY x.reason NULLS LAST"""
    return con.execute(q).df().fillna({"reason": "All"})


def main():
    d = load()
    con = duckdb.connect(str(DB_PATH))
    con.execute("SET memory_limit = '4GB'")
    ft = forecast_table(d, load_forecasts())  # noqa: F841  (read by DuckDB)
    con.execute("CREATE OR REPLACE TABLE fct_forecast AS SELECT * FROM ft")
    run_sql(con, "04_kpis.sql")
    run_sql(con, "05_exceptions.sql", first=FIRST_REVIEW, method=METHOD)
    save = lambda name, q: con.execute(q).df().to_csv(OUT_DIR / f"{name}.csv", index=False)
    save("kpi_method", "SELECT * FROM kpi_method ORDER BY period, wmape")
    save("kpi_horizon", "SELECT * FROM kpi_horizon WHERE period = 'test' ORDER BY method, horizon")
    save("kpi_group", "SELECT * FROM kpi_group ORDER BY method, cat_id, dept_id, store_id")
    save("kpi_week", """SELECT target_week, w.week_start, w.events, method, SUM(units) AS units, SUM(abs_error) / SUM(units) AS wmape, SUM(error) / SUM(units) AS bias
                        FROM kpi_cell JOIN dim_week w ON w.week = target_week WHERE period = 'test' AND method IN ('naive', 'ml_mean') AND horizon = 1
                        GROUP BY ALL ORDER BY method, target_week""")
    save("exceptions_last_review", f"""SELECT cat_id, rank_in_category, item_id, store_id, units, ROUND(forecast, 1) AS forecast, ROUND(error_value, 2) AS error_value,
                        ROUND(bias_8w, 3) AS bias_8w, ROUND(price_change, 3) AS price_change, reason FROM rpt_review
                        WHERE review = (SELECT MAX(review) FROM rpt_review) AND rank_in_category <= {LIST_SIZE} ORDER BY cat_id, rank_in_category""")
    save("exception_share", f"""SELECT review, COUNT(*) AS series, SUM(CASE WHEN rank_in_category <= {LIST_SIZE} THEN 1 ELSE 0 END) AS listed,
                        SUM(error_value) AS error_value, SUM(CASE WHEN rank_in_category <= {LIST_SIZE} THEN error_value ELSE 0 END) AS listed_value
                        FROM rpt_review GROUP BY review ORDER BY review""")
    save("exception_reasons", f"""SELECT reason, COUNT(*) AS items, SUM(error_value) AS error_value, AVG(CASE WHEN forecast > units THEN 1 ELSE 0 END) AS share_over
                        FROM rpt_review WHERE rank_in_category <= {LIST_SIZE} GROUP BY reason ORDER BY error_value DESC""")
    override_test(con).to_csv(OUT_DIR / "override_test.csv", index=False)


if __name__ == "__main__":
    main()
