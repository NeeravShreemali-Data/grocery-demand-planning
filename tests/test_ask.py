"""The question layer: nothing outside the lists can run, and code writes every figure."""
import json

import duckdb
import pytest

from src.demand.ask.evaluate import questions, same
from src.demand.ask.layer import answer, check, to_sql
from src.demand.ask.planner import Rules, plan

OK = {"can_answer": True, "measure": "wmape"}


@pytest.fixture
def con():
    c = duckdb.connect()
    c.execute("""CREATE TABLE kpi_cell AS SELECT * FROM (VALUES
        ('test', 'ml_mean', 1, 1, '2015-12', 'CA', 'FOODS_1', 'FOODS', 'CA_1', 1, 100, 20, -10, 40.0, 200.0),
        ('test', 'ml_mean', 2, 2, '2015-12', 'CA', 'FOODS_1', 'FOODS', 'CA_1', 1, 100, 40, 10, 80.0, 200.0),
        ('test', 'ml_mean', 1, 1, '2015-12', 'TX', 'HOBBIES_1', 'HOBBIES', 'TX_1', 1, 50, 30, 30, 90.0, 150.0),
        ('test', 'naive', 1, 1, '2015-12', 'CA', 'FOODS_1', 'FOODS', 'CA_1', 1, 100, 50, 0, 99.0, 200.0),
        ('dev', 'ml_mean', 1, 1, '2015-01', 'CA', 'FOODS_1', 'FOODS', 'CA_1', 1, 999, 999, 999, 999.0, 999.0))
        t(period, method, horizon, target_week, month, state_id, dept_id, cat_id, store_id, n, units, abs_error, error, error_value, sales_value)""")
    return c


def test_answers_by_hand(con):
    assert answer(con, OK)["rows"] == [(pytest.approx(90 / 250),)]                                     # the method in use, test year only
    assert answer(con, {**OK, "filters": {"method": "naive"}})["rows"] == [(.5,)]
    assert answer(con, {**OK, "group_by": "state", "order": "highest", "limit": 1})["rows"] == [("TX", pytest.approx(.6))]
    r = answer(con, {**OK, "measure": "bias", "filters": {"category": "FOODS", "weeks_ahead": "1"}})
    assert r["rows"] == [(pytest.approx(-.1),)] and "-10.0%" in r["text"]


def test_totals_are_not_counted_once_per_forecast(con):
    assert answer(con, {**OK, "measure": "units"})["rows"] == [(150,)]                                 # not 250
    assert answer(con, {**OK, "measure": "error_value"})["rows"] == [(130.0,)]


@pytest.mark.parametrize("bad", [
    {}, None, {**OK, "measure": "profit"}, {**OK, "group_by": "item"}, {**OK, "filters": {"store": "ON_1"}}, {**OK, "filters": {"month": "2013-01"}},
    {**OK, "filters": {"store": "CA_1' OR 1=1 --"}}, {**OK, "limit": 1000}, {**OK, "limit": "1; DROP TABLE kpi_cell"}, {**OK, "order": "random()"}, {**OK, "sql": "DROP TABLE x"}])
def test_anything_outside_the_lists_is_refused(con, bad):
    assert check(bad)
    with pytest.raises((ValueError, AttributeError, TypeError)):
        answer(con, bad)


def test_values_never_reach_the_sql_text():
    sql, args = to_sql({**OK, "filters": {"store": "CA_1"}})
    assert "CA_1" not in sql and "CA_1" in args


class Fake:
    name = "fake"

    def __init__(self, *r):
        self.r, self.seen = list(r), []

    def reply(self, messages):
        self.seen.append(messages[-1]["content"])
        return self.r.pop(0)


def test_one_correction_then_give_up():
    c = Fake('{"can_answer": true, "measure": "accuracy"}', json.dumps(OK))
    r = plan(c, "q")
    assert r["attempts"] == 2 and r["form"] == OK and "measure must be one of" in c.seen[1]
    assert plan(Fake("not json", "still not"), "q")["form"] is None


def test_every_reference_form_is_valid_and_parts_do_not_overlap():
    qs = list(questions())
    assert all(check(ref) == [] for _, _, ref in qs) and len({q for _, q, _ in qs}) == len(qs) == 36


def test_scoring_needs_the_same_rows_in_the_same_order():
    assert same([("a", 1.0)], [("a", 1.0)]) and not same([("a", 1.0), ("b", 2.0)], [("b", 2.0), ("a", 1.0)])
    assert same(None, None) and not same(None, [(1.0,)])


def test_rules_need_no_model():
    assert plan(Rules(), "What was our overall WMAPE?")["form"]["measure"] == "wmape"
