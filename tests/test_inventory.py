import numpy as np
import pandas as pd

from src.demand.inventory import at_fill_rate, order_up_to, recent_error, simulate


def test_simulation_by_hand():
    # Level 10 every week. Week 1: 10 on the shelf, sell 6, 4 left; nothing was ordered (shelf was full).
    # Friday: order 6, which arrives after week 2. Week 2: want 6, only 4 there. Then 6 arrive. Week 3: sell 6.
    sold, stock = simulate(np.array([[6., 6, 6]]), np.full((1, 3), 10.))
    assert sold.tolist() == [[6, 4, 6]] and stock.tolist() == [[4, 0, 0]]


def test_no_unit_is_created_or_lost():
    rng = np.random.default_rng(0)
    demand, level = rng.poisson(5, (50, 30)).astype(float), np.full((50, 30), 12.)
    sold, stock = simulate(demand, level)
    assert (sold <= demand).all() and (stock >= 0).all() and (stock <= 12).all()


def test_order_up_to_rounds_up_and_never_goes_negative():
    assert order_up_to(np.array([3.2, 0, 5]), 1.0, np.array([1.0, 0, -9])).tolist() == [5, 0, 0]


def test_recent_error_only_uses_known_errors():
    e = np.zeros((1, 10)); e[0, 5] = 4
    r = recent_error(e, window=3)[0]
    assert (r[:7] == 0).all()                                   # the week-5 error is not known until week 7
    assert np.isclose(r[7], np.sqrt(16 / 3)) and np.isclose(r[9], np.sqrt(16 / 3))


def test_stock_at_a_given_fill_rate():
    c = pd.DataFrame({"method": "m", "fill_rate": [.9, .96], "stock_value": [100, 160], "weeks_of_supply": [1, 2], "z": [0, 1]})
    assert np.isclose(at_fill_rate(c, .93).stock_value[0], 130) and np.isnan(at_fill_rate(c, .99).stock_value[0])
