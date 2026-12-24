from tests.conftest import DAYS, ITEMS


def one(con, q):
    return con.execute(q).fetchone()


def test_reshape_keeps_every_unit(tiny):
    assert one(tiny, "SELECT COUNT(*), SUM(units), MIN(d), MAX(d) FROM stg_daily") == (len(ITEMS) * DAYS, sum(map(sum, ITEMS.values())), 1, DAYS)
    assert one(tiny, "SELECT units FROM stg_daily JOIN dim_series USING (series_id) WHERE item_id = 'FOODS_1_002' AND d = 71") == (0,)


def test_weeks_are_full_and_start_when_the_item_does(tiny):
    assert one(tiny, "SELECT MAX(week) FROM fct_week") == (14,)                     # days 99-100 are a part week
    assert one(tiny, "SELECT MIN(week), MAX(units) FROM fct_week JOIN dim_series USING (series_id) WHERE item_id = 'HOBBIES_1_002'") == (3, 21)
    assert one(tiny, "SELECT units, price, sales_value FROM fct_week JOIN dim_series USING (series_id) WHERE item_id = 'FOODS_1_001' AND week = 11") == (14, 3.0, 42.0)
    assert one(tiny, "SELECT snap_ca, n_events, events FROM dim_week WHERE week = 13") == (3, 1, "Easter")


def test_only_unusual_gaps_are_flagged(tiny):
    got = tiny.execute("SELECT item_id, first_day, days, units_expected, kind FROM rpt_stockouts JOIN dim_series USING (series_id) ORDER BY item_id").fetchall()
    assert got == [("FOODS_1_002", 71, 7, 14.0, "suspected stockout"), ("HOUSEHOLD_1_001", 61, 40, 200.0, "off sale")]


def test_real_data_reconciles(real):
    days, units = one(real, "SELECT COUNT(*), SUM(units) FROM stg_daily")
    assert (days, units) == (30490 * 1969, 68_156_315)
    left_out = one(real, "SELECT SUM(units) FROM stg_daily WHERE week = 282")[0]
    assert one(real, "SELECT SUM(units) FROM fct_week")[0] == units - left_out
