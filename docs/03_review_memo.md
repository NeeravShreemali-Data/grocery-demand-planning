# Review memo

**To:** Demand planning manager
**Subject:** Is the forecast worth having, and where should planners look?
**Period:** The last 52 weeks, June 2015 to June 2016

## The answer

**Yes. The ML forecast cuts error from 45.9% to 38.5%, and would hold about 26% less stock for the same 95% fill rate than repeating last week.** The fairer
comparison is with a good simple method: against exponential smoothing the error is 2.5 points lower and the stock 8% lower. That smaller gain is what
the model has to pay for itself with.

## Accuracy

| Method | WMAPE | Bias | FVA, points |
| --- | --- | --- | --- |
| ML model, median | 38.1% | -8.6% | +7.8 |
| **ML model (in use)** | **38.5%** | **-3.1%** | **+7.4** |
| Exponential smoothing | 41.0% | -1.6% | +4.9 |
| Four-week average | 41.4% | -1.1% | +4.5 |
| Repeat last week | 45.9% | -0.7% | 0.0 |
| Same week last year | 64.0% | -8.4% | -18.1 |

- The ML model beat exponential smoothing in all 52 weeks, all 10 stores and all 7 departments.
- **Same week last year is worse than doing nothing.** It should not be used as a fallback.
- Error grows with distance: 34.9% one week ahead, 41.3% four weeks ahead.
- HOBBIES_2 is the hardest department (76.9%) and FOODS_3 the largest.

## Where planners should look

Checking 300 items a review, 1% of the range, covers **11% of the value of all forecast errors**. A likely reason is attached to 40% of them:
suspected stockouts, items off sale, persistent bias and price changes. The rest have no single reason in this data.

**Do not correct the listed forecasts automatically.** I tested it: scaling each listed item by its recent bias raised the error on those items over the next 4 weeks
from 30.5% to 36.7%, and made it worse for every reason. By the time a miss is on the list, the model has already seen it. The list tells a
person what to investigate, not which number to change.

## Recommendation

1. Use the ML forecast, and keep exponential smoothing running beside it as the benchmark to beat.
2. Start each review with suspected stockouts and off-sale items: those need a fact from the store, not a better model.
3. Track bias every review. The model runs 3.1% low.
4. Try the stock levels in a few stores first. The 26% and 8% come from a simulation, not from real shelves.
