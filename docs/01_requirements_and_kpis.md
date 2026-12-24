# Requirements and KPI definitions

The retailer is Walmart (public data); the request below is written for this project.

## The request

**From:** Demand planning manager

> We forecast 30,000 item-store pairs every week. Nobody can check them all. Is our forecast better than doing nothing clever, which ones should
> planners look at first, and what would a better forecast save us in stock?

| Who | What they need |
| --- | --- |
| Demand planning manager | Accuracy and bias against a simple benchmark, every review |
| Category planners | A short list of the forecasts worth checking, with a likely reason |
| Store operations | Fewer empty shelves |
| Supply chain finance | What accuracy is worth in stock |

## KPI definitions

| Measure | Definition | Why it is used |
| --- | --- | --- |
| WMAPE | Sum of absolute errors divided by units sold | Works when many items sell zero in a week, where ordinary percentage error cannot |
| Bias | Sum of (forecast minus sold) divided by units sold | Above zero means too much stock; below zero means empty shelves. Two forecasts with equal error can have very different bias |
| Forecast value added (FVA) | WMAPE of repeating last week, minus WMAPE of the method | If it is not above zero, the forecast is not worth its cost |
| Error value | Units of error times shelf price | Ranks the exception list by money, not by percentage |
| Fill rate | Units sold divided by units wanted, in the stock simulation | What the customer experiences |
| Stock at a fill rate | Average week-end stock needed to reach it | Turns accuracy into money |

**Grain:** one item in one store for one week (Saturday to Friday). **Horizon:** 1 to 4 weeks ahead, pooled unless stated.
SQL: `sql/04_kpis.sql`. Ratios are always calculated from sums, never by averaging percentages.
