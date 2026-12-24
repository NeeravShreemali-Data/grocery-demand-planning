"""Paths, periods and planning assumptions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR, SQL_DIR, OUT_DIR = ROOT / "data" / "raw", ROOT / "sql", ROOT / "outputs"
WORK_DIR = ROOT / "data" / "work"            # forecasts and other large files, not in git
DB_PATH = ROOT / "data" / "m5.duckdb"
SEED = 2026

N_WEEKS = 281                                # full weeks, Saturday to Friday; the last 2 days are left out
DEV = (178, 229)                             # weeks used to choose settings
TEST = (230, 281)                            # the last 52 weeks, used once for the results
HORIZON = 4                                  # forecast 1 to 4 weeks ahead

LIST_SIZE = 100                              # exceptions per category planner per review
LEAD_WEEKS = 1                               # an order placed on Friday sells from the week after next
