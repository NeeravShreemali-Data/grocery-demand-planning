"""A tiny raw dataset in the shape of the M5 files, so the SQL can be tested without the real data."""
import csv

import duckdb
import pandas as pd
import pytest

from src.demand.build_db import build
from src.demand.config import DB_PATH

DAYS = 100
STEADY = [2] * DAYS                                     # sells 2 a day
GAP = [2] * 70 + [0] * 7 + [2] * 23                     # 7 empty days where 14 units were expected
SLOW = [1 if i % 10 == 0 else 0 for i in range(DAYS)]   # zeros are normal for this one
LATE = [0] * 14 + [3] * 86                              # on sale (priced) from week 3
DROPPED = [5] * 60 + [0] * 40                           # 40 empty days: off sale
ITEMS = {"FOODS_1_001": STEADY, "FOODS_1_002": GAP, "HOBBIES_1_001": SLOW, "HOBBIES_1_002": LATE, "HOUSEHOLD_1_001": DROPPED}


@pytest.fixture(scope="session")
def tiny(tmp_path_factory):
    raw = tmp_path_factory.mktemp("raw")
    dates = pd.date_range("2011-01-29", periods=DAYS)
    pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "wm_yr_wk": [11101 + i // 7 for i in range(DAYS)], "weekday": dates.day_name(), "wday": 1, "month": dates.month,
                  "year": dates.year, "event_name_1": ["Easter" if i == 85 else "NA" for i in range(DAYS)], "event_type_1": ["Cultural" if i == 85 else "NA" for i in range(DAYS)],
                  "event_name_2": "NA", "event_type_2": "NA", "snap_CA": [i % 2 for i in range(DAYS)], "snap_TX": 0, "snap_WI": 0}).to_csv(raw / "calendar.csv", index=False)
    split = DAYS - 28
    for name, a, b in (("sales_train_evaluation", 0, split), ("sales_test_evaluation", split, DAYS)):
        with open(raw / f"{name}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["item_id", "dept_id", "cat_id", "store_id", "state_id"] + [f"d_{i + 1}" for i in range(a, b)])
            for item, u in ITEMS.items():
                w.writerow([item, item[:-4], item.split("_")[0], "CA_1", "CA"] + u[a:b])
    pd.DataFrame([("CA_1", i, 11101 + w, 2.5 if w < 10 else 3.0) for i in ITEMS for w in range(DAYS // 7 + 1) if not (i == "HOBBIES_1_002" and w < 2)],
                 columns=["store_id", "item_id", "wm_yr_wk", "sell_price"]).to_csv(raw / "sell_prices.csv", index=False)
    return build(duckdb.connect(), raw)


@pytest.fixture(scope="session")
def real():
    if not DB_PATH.exists():
        pytest.skip("needs the M5 files; see README")
    return duckdb.connect(str(DB_PATH), read_only=True)
