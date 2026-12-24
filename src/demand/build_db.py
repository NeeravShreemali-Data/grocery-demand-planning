"""Raw CSV files to the planning table, in DuckDB."""
import duckdb

from .config import DB_PATH, RAW_DIR, SQL_DIR


def run_sql(con, name, **kw):
    con.execute((SQL_DIR / name).read_text().format(**kw) if kw else (SQL_DIR / name).read_text())


def build(con, raw=RAW_DIR):
    run_sql(con, "01_staging.sql", raw=raw)
    run_sql(con, "02_weekly.sql")
    run_sql(con, "03_stockouts.sql")
    return con


if __name__ == "__main__":
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("SET memory_limit = '4GB'; SET preserve_insertion_order = false")
    build(con)
    print(con.execute("SELECT COUNT(*), SUM(units), COUNT(DISTINCT series_id), MAX(week) FROM fct_week").fetchone())
