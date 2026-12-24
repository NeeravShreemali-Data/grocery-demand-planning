"""Forecast logic, above all that a forecast never sees the future."""
import numpy as np
import pandas as pd
import pytest

from src.demand.config import N_WEEKS
from src.demand.data import Data
from src.demand.forecast import EVENTS, Features, average_4_weeks, naive, same_week_last_year, smooth_levels


def make(seed=0):
    rng = np.random.default_rng(seed)
    y = rng.poisson(5, (6, N_WEEKS)).astype(np.float32)
    y[5, :200] = np.nan                                                  # launched in week 201
    p = np.where(np.isnan(y), np.nan, 2).astype(np.float32)
    s = pd.DataFrame({"dept_id": ["A", "A", "B", "B", "A", "B"], "store_id": ["CA_1"] * 6, "cat_id": ["C"] * 6, "state_id": ["CA"] * 6})
    ev = [None] * N_WEEKS
    ev[230], ev[231] = "OrthodoxChristmas", "Christmas, Chanukah End"
    w = pd.DataFrame({"week": range(1, N_WEEKS + 1), "week_of_year": 1, "snap_ca": 1, "snap_tx": 0, "snap_wi": 0, "n_events": 0, "events": ev})
    return Data(y, p, np.zeros_like(y), s, w)


def test_simple_methods():
    d = make()
    t = 230
    assert np.array_equal(naive(d, t)[0], [d.units[0, 229]] * 4)
    assert np.allclose(average_4_weeks(d, t)[1], d.units[1, 226:230].mean())
    assert np.array_equal(same_week_last_year(d, t)[2], d.units[2, 178:182])
    assert np.array_equal(same_week_last_year(d, t)[5], naive(d, t)[5])          # no last year, so repeat last week


def test_smoothing_by_hand():
    y = np.array([[np.nan, 10, 20, 0]], np.float32)
    assert np.allclose(smooth_levels(y, np.array([.5]))[0, 1:], [10, 15, 7.5])


@pytest.mark.parametrize("t", [120, 229, 277])
def test_features_do_not_see_the_future(t):
    d, e = make(), make()
    e.units[:, t:] = 999                                                 # change everything after week t
    e.zero_days[:, t:] = 7
    a, b = Features(d).at(t), Features(e).at(t)
    assert np.array_equal(a[0], b[0], equal_nan=True)
    assert not np.array_equal(a[1], b[1])                                # the targets did change


def test_training_targets_stop_at_the_forecast_week(monkeypatch):
    F, seen = Features(make()), []
    monkeypatch.setattr(F, "at", lambda t, rows=None: (seen.append(t), (np.zeros((1, 1)), np.zeros(1)))[1])
    monkeypatch.setattr("src.demand.forecast.TRAIN_ROWS", 104 * 4)
    F.training(229, np.random.default_rng(0))
    assert max(seen) + 4 == 229 and len(seen) == 104


def test_new_items_wait_for_their_first_week():
    rows = Features(make()).at(200)[2]
    assert 5 not in rows and 5 in Features(make()).at(201)[2]


def test_holidays_are_matched_exactly():
    F = Features(make())
    assert F.event[230] == 0 and F.event[231] == EVENTS.index("Christmas") + 1
