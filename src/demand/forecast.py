"""Weekly forecasts, 1 to 4 weeks ahead, for every item in every store.

A forecast made at the end of week t uses sales up to week t only. Prices and events in the weeks
being forecast are treated as known, because the retailer sets its own prices and calendar.
Array columns are 0-based, so "week t" below is column t - 1.
"""
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd

from .config import DEV, HORIZON, N_WEEKS, OUT_DIR, SEED, TEST, WORK_DIR
from .data import Data, load

REFIT = 4                                    # weeks between refits
TRAIN_WEEKS, TRAIN_ROWS = 104, 1_500_000
PARAMS = dict(learning_rate=.08, num_leaves=127, min_data_in_leaf=100, feature_fraction=.7, bagging_fraction=.8,
              bagging_freq=1, max_bin=127, num_threads=2, seed=SEED, verbose=-1, deterministic=True, force_row_wise=True)
OBJECTIVES = {"ml_mean": dict(objective="tweedie", tweedie_variance_power=1.2), "ml_median": dict(objective="l1")}
ROUNDS = 300
EVENTS = ["Christmas", "Thanksgiving", "Easter", "SuperBowl", "LaborDay", "MemorialDay", "NewYear", "IndependenceDay", "Halloween", "ValentinesDay"]


# ---- simple methods: each returns the forecast for weeks t+1..t+4 -------------------------------------
def naive(d: Data, t):
    return np.repeat(d.units[:, t - 1:t], HORIZON, axis=1)


def same_week_last_year(d: Data, t):
    out = d.units[:, t - 52:t - 52 + HORIZON].copy()
    return np.where(np.isnan(out), naive(d, t), out)


def average_4_weeks(d: Data, t):
    with np.errstate(all="ignore"):
        return np.repeat(_nanmean(d.units[:, t - 4:t])[:, None], HORIZON, axis=1)


def _nanmean(a):
    n = (~np.isnan(a)).sum(axis=1)
    return np.where(n > 0, np.nansum(a, axis=1) / np.maximum(n, 1), np.nan).astype(np.float32)


def smooth_levels(y, alpha):
    """Simple exponential smoothing level after every week. alpha: one value per series."""
    level, out = np.full(len(y), np.nan, np.float32), np.empty_like(y)
    for w in range(y.shape[1]):
        v = y[:, w]
        level = np.where(np.isnan(level), v, np.where(np.isnan(v), level, level + alpha * (v - level)))
        out[:, w] = level
    return out


def choose_alpha(d: Data, grid=(.05, .1, .15, .2, .3, .4, .5)):
    """Per department, the alpha with the lowest squared error on the development weeks."""
    y, dept = d.units, d.series.dept_id.to_numpy()
    scores = {}
    for a in grid:
        lv = smooth_levels(y, np.full(len(y), a, np.float32))
        err = sum((y[:, w - 1] - lv[:, w - h - 1]) ** 2 for w in range(DEV[0], DEV[1] + 1) for h in (1, 4))
        scores[a] = pd.Series(np.nan_to_num(err)).groupby(dept).sum()
    return pd.DataFrame(scores).idxmin(axis=1)


# ---- machine learning -------------------------------------------------------------------------------
class Features:
    def __init__(self, d: Data):
        self.d, y = d, d.units
        self.first = np.where(~np.isnan(y), np.arange(N_WEEKS), N_WEEKS).min(axis=1)
        c = d.series
        self.static = np.column_stack([c[k].astype("category").cat.codes for k in ("dept_id", "store_id", "cat_id", "state_id")]).astype(np.float32)
        grp = (c.dept_id + c.store_id).astype("category").cat.codes.to_numpy()
        tot = np.zeros((grp.max() + 1, N_WEEKS), np.float32)
        np.add.at(tot, grp, np.nan_to_num(y))
        self.grp, self.tot = grp, tot
        w = d.weeks
        self.snap = np.column_stack([w[f"snap_{s.lower()}"] for s in ("CA", "TX", "WI")]).astype(np.float32)
        self.state = c.state_id.map({"CA": 0, "TX": 1, "WI": 2}).to_numpy()
        ev = w.events.fillna("").str.replace("[' ]", "", regex=True)
        self.event = np.zeros(N_WEEKS, np.float32)
        for k, e in enumerate(EVENTS, 1):
            self.event[ev.map(lambda x, e=e: e in x.split(",")).to_numpy()] = k
        self.n_ev, self.woy = w.n_events.to_numpy(np.float32), w.week_of_year.to_numpy(np.float32)
        self.names = (["last_1", "last_2", "mean_4", "mean_8", "mean_13", "mean_26", "mean_52", "sd_13", "zero_weeks_13", "zero_days_end",
                       "zero_days_end_prev", "age_weeks", "group_trend"] +
                      ["horizon", "week_of_year", "event", "n_events", "event_prev_week", "snap_days", "price", "price_vs_13w", "price_vs_last",
                       "last_year", "last_year_3w", "group_season"] + ["dept", "store", "cat", "state"])

    def at(self, t, rows=None):
        """Features and targets for forecasts made at the end of week t. Returns X, y, series, horizon."""
        d, y = self.d, self.d.units
        rows = np.arange(len(y)) if rows is None else rows
        rows = rows[self.first[rows] < t]
        past = y[rows, :t]
        m = lambda k: _nanmean(past[:, -k:])
        m13, z = m(13), past[:, -13:]
        with np.errstate(all="ignore"):
            sd = np.sqrt(np.nanmean((z - m13[:, None]) ** 2, axis=1))
        g = self.tot[self.grp[rows]]
        base = [past[:, -1], past[:, -2], m(4), m(8), m13, m(26), m(52), sd, np.nansum(z == 0, axis=1), d.zero_days[rows, t - 1],
                d.zero_days[rows, t - 2], t - self.first[rows], g[:, t - 4:t].mean(1) / np.maximum(g[:, t - 26:t].mean(1), 1)]
        base = np.column_stack(base).astype(np.float32)
        p13 = _nanmean(d.price[rows, t - 13:t])
        X, Y, S, H = [], [], [], []
        for h in range(1, HORIZON + 1):
            w = t + h - 1                                           # column of the target week
            if w >= N_WEEKS:
                break
            one, pr = np.ones(len(rows), np.float32), d.price[rows, w]
            season = g[:, w - 52] / np.maximum(g[:, w - 64:w - 40].mean(1), 1) if w >= 64 else one * np.nan
            X.append(np.column_stack([base, one * h, one * self.woy[w], one * self.event[w], one * self.n_ev[w], one * self.event[w - 1],
                                      self.snap[w, self.state[rows]], pr, pr / p13, pr / d.price[rows, t - 1],
                                      y[rows, w - 52] if w >= 52 else one * np.nan,
                                      _nanmean(y[rows, w - 53:w - 50]) if w >= 53 else one * np.nan, season, self.static[rows]]))
            Y.append(y[rows, w]); S.append(rows); H.append(np.full(len(rows), h))
        return np.concatenate(X).astype(np.float32), np.concatenate(Y), np.concatenate(S), np.concatenate(H)

    def training(self, t, rng):
        """A random sample of forecasts whose target week is no later than week t."""
        origins = np.arange(t - HORIZON - TRAIN_WEEKS + 1, t - HORIZON + 1)
        per = int(TRAIN_ROWS / len(origins) / HORIZON)
        parts = [self.at(o, rng.choice(len(self.d.units), per, replace=False))[:2] for o in origins]
        return np.concatenate([a for a, _ in parts]), np.concatenate([b for _, b in parts])


def fit(F: Features, t, objective):
    X, y = F.training(t, np.random.default_rng(SEED + t))
    ds = lgb.Dataset(X, y, feature_name=F.names, categorical_feature=["event", "dept", "store", "cat", "state"], free_raw_data=True)
    return lgb.train({**PARAMS, **OBJECTIVES[objective]}, ds, ROUNDS)


def ml_forecasts(F: Features, first, last, objective, log=True):
    """Forecasts from every week in [first, last], refitting every 4 weeks. Shape: series x origins x horizon."""
    n = len(F.d.units)
    out = np.full((n, last - first + 1, HORIZON), np.nan, np.float32)
    model = None
    for k, t in enumerate(range(first, last + 1)):
        if k % REFIT == 0:
            s = time.time()
            model = fit(F, t, objective)
            if log:
                print(f"{objective} week {t}: fitted in {time.time() - s:.0f} s", flush=True)
        X, _, rows, h = F.at(t)
        out[rows, k, h - 1] = np.maximum(model.predict(X), 0)
    return out, model


def simple_forecasts(d: Data, first, last, alpha):
    lv = smooth_levels(d.units, d.series.dept_id.map(alpha).to_numpy(np.float32))
    fns = {"naive": naive, "last_year": same_week_last_year, "average_4": average_4_weeks,
           "smoothing": lambda d, t: np.repeat(lv[:, t - 1:t], HORIZON, axis=1)}
    out = {}
    for name, f in fns.items():
        a = np.full((len(d.units), last - first + 1, HORIZON), np.nan, np.float32)
        for k, t in enumerate(range(first, last + 1)):
            g = f(d, t)
            a[:, k, :g.shape[1]] = g
        out[name] = a
    return out


def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    d = load()
    F = Features(d)
    alpha = choose_alpha(d)
    alpha.rename("alpha").to_csv(OUT_DIR / "smoothing_alpha.csv")
    first, last = DEV[0] - 1, TEST[1] - 1             # week at whose end the first and last forecasts are made
    np.savez(WORK_DIR / "simple.npz", **simple_forecasts(d, first, last, alpha))
    for obj in (sys.argv[1:] or OBJECTIVES):
        f, model = ml_forecasts(F, first, last, obj)
        np.save(WORK_DIR / f"{obj}.npy", f)
        pd.Series(model.feature_importance("gain"), F.names, name="gain").sort_values(ascending=False).to_csv(OUT_DIR / f"importance_{obj}.csv")


if __name__ == "__main__":
    main()
