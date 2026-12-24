# Method

## Periods

| Period | Weeks | Used for |
| --- | --- | --- |
| Development | 178-229 (52 weeks) | Choosing the smoothing settings and which model to use |
| Test | 230-281 (52 weeks, to 17 June 2016) | The results. Not used for any choice |

Every week a new forecast is made for the next 4 weeks. The machine learning models are refitted every 4 weeks, only on weeks that had already
ended. `tests/test_forecast.py` changes every value after the forecast week and checks that the inputs stay the same.

**Assumed known in advance:** prices, holidays and SNAP days in the weeks being forecast, because a retailer sets its own prices and calendar.
A new item is forecast from its second week on sale.

## Methods compared

| Method | How it works |
| --- | --- |
| Repeat last week | The benchmark every method must beat |
| Same week last year | Last year's sales in the same week |
| Four-week average | Average of the last 4 weeks |
| Exponential smoothing | Recent weeks count more; one setting per department, chosen on development weeks |
| ML model (in use) | One LightGBM model for all items, trained to predict the average (Tweedie), 29 inputs: recent sales, last year, price, holidays, store and department |
| ML model, median | The same model trained to make the absolute error as small as possible |

## Why the most accurate model is not the one in use

Most items sell a few units a week, and for them the median is below the average. A model trained only for small errors learns to aim low. On the
development weeks it had the smallest error (41.2% against 41.8%) but under-forecast by 7.7%, against 1.9%. The average model was chosen there,
before the test year was looked at.

In the stock simulation the two end up almost equal once each carries enough safety stock, so the choice matters most when the forecast itself is used
as the order.

## Stock simulation

Every Friday each item is ordered up to: the forecast for the next 2 weeks plus safety stock. Orders arrive a week later. Unmet demand is lost.
Safety stock is a multiple of that method's own recent error, so a worse forecast has to carry more stock. The multiple is varied to draw the whole curve, and
methods are compared at the same fill rate. 29,971 item-store pairs on sale at least 13 weeks before the test year are included.

## Suspected stockouts

The data does not say when a shelf was empty. A run of zero-sales days is flagged when at least 10 units would have been expected at the item's
usual rate. Runs of up to 28 days are called suspected stockouts; longer ones "off sale", because some last over three years.

## Limits

- The stores are in the United States, not Canada.
- Recorded sales stand in for demand. Demand on empty-shelf days is unknown, which flatters every method.
- Stock is valued at shelf price because the data has no costs. The simulation has no case sizes, shelf space or spoilage.
- The model under-forecast by 3.1% in the test year, more than the simple methods. That should be watched in use.
