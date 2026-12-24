"""What a better forecast is worth in stock. Every method runs the same shop for 52 weeks.

Each Friday the shop orders up to: forecast for the next two weeks + safety stock. An order made at the end
of week t arrives at the end of week t+1, so it can be sold from week t+2. Unmet demand is lost.
Safety stock = z x the method's own recent error over two weeks (root mean square, last 26 weeks), so a
less accurate forecast has to carry more stock for the same service.
Recorded sales stand in for demand; true demand on empty-shelf days is unknown.
"""
import numpy as np
import pandas as pd

from .config import DEV, OUT_DIR, TEST, WORK_DIR
from .data import load

Z = (0, .25, .5, .75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3)
WINDOW = 26


def order_up_to(two_week_forecast, z, error_rms):
    return np.ceil(np.maximum(two_week_forecast + z * error_rms, 0))


def simulate(demand, target_levels):
    """demand and target_levels: series x weeks. target_levels[:, k] is the order-up-to level set at the end
    of the week before demand[:, k]. Starts with the shelf at the first level. Returns sold, stock at week end."""
    n, k = demand.shape
    on_hand = target_levels[:, 0].copy()
    sold, stock = np.zeros((n, k)), np.zeros((n, k))
    for w in range(k):
        order = np.maximum(target_levels[:, w] - on_hand, 0)             # placed the Friday before week w
        sold[:, w] = np.minimum(on_hand, demand[:, w])
        stock[:, w] = on_hand - sold[:, w]
        on_hand = stock[:, w] + order                                    # arrives at the end of week w
    return sold, stock


def recent_error(two_week_error, window=WINDOW):
    """Root mean square of the last `window` two-week errors that were already known when each order is placed."""
    e2 = np.nan_to_num(two_week_error.astype(np.float64)) ** 2
    ok = ~np.isnan(two_week_error)
    c, n = np.cumsum(e2, axis=1), np.cumsum(ok, axis=1)
    lag = lambda a, k: np.concatenate([np.zeros((len(a), k)), a[:, :-k]], axis=1)
    # the error of the forecast made at origin o is known two weeks later
    total, count = lag(c, 2) - lag(c, 2 + window), lag(n, 2) - lag(n, 2 + window)
    return np.sqrt(total / np.maximum(count, 1))


def run(d, forecasts: dict, z_values=Z):
    first = DEV[0] - 1                                   # origin week of the first forecast column
    a, b = TEST
    price = d.price[:, a - 1:b]
    known = ~np.isnan(d.units[:, a - 14])                # on sale at least 13 weeks before the test year
    demand = d.units[:, a - 1:b][known]
    rows = []
    for name, f in forecasts.items():
        two = np.maximum(f[:, :, 0], 0) + np.maximum(f[:, :, 1], 0)
        k = np.arange(two.shape[1])
        w1, w2 = first + k, first + k + 1                # columns of the two target weeks
        actual = np.full(two.shape, np.nan)
        ok = w2 < d.units.shape[1]
        actual[:, ok] = d.units[:, w1[ok]] + d.units[:, w2[ok]]
        rms = recent_error(actual - two)
        cols = np.arange(a - 1, b) - first               # origins a-1 .. b-1
        two_t = np.where(np.isnan(two[:, cols]), 2 * f[:, cols, 0], two[:, cols])[known]
        for z in z_values:
            sold, stock = simulate(demand, order_up_to(two_t, z, rms[:, cols][known]))
            rows.append({"method": name, "z": z, "fill_rate": sold.sum() / demand.sum(), "stock_units": stock.sum(0).mean(),
                         "stock_value": (stock * price[known]).sum(0).mean(), "weeks_of_supply": stock.sum() / demand.sum(),
                         "lost_sales_value": ((demand - sold) * price[known]).sum(), "series": int(known.sum())})
    return pd.DataFrame(rows)


def at_fill_rate(curve: pd.DataFrame, target: float) -> pd.DataFrame:
    """Stock each method needs for the same fill rate, read off its curve by straight lines between points."""
    out = []
    for m, g in curve.groupby("method", sort=False):
        g = g.sort_values("fill_rate")
        inside = g.fill_rate.min() <= target <= g.fill_rate.max()
        out.append({"method": m, "fill_rate": target,
                    **{c: float(np.interp(target, g.fill_rate, g[c])) if inside else np.nan for c in ("stock_value", "weeks_of_supply", "z")}})
    return pd.DataFrame(out)


def load_forecasts():
    f = dict(np.load(WORK_DIR / "simple.npz"))
    for m in ("ml_mean", "ml_median"):
        f[m] = np.load(WORK_DIR / f"{m}.npy")
    return f


def main():
    d = load()
    curve = run(d, load_forecasts())
    curve.to_csv(OUT_DIR / "stock_curve.csv", index=False)
    pd.concat([at_fill_rate(curve, t) for t in (.93, .95, .97)]).to_csv(OUT_DIR / "stock_at_fill_rate.csv", index=False)


if __name__ == "__main__":
    main()
