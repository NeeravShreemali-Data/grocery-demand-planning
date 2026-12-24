# Data

The [M5 Forecasting - Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy) dataset: Walmart unit sales for 3,049 items in 10
US stores. The files are not in this repository; Kaggle's competition rules apply to them.

Put these in `data/raw/`:

| File | What it holds |
| --- | --- |
| `sales_train_evaluation.csv` | Units sold per item, store and day, days 1 to 1,941 |
| `sales_test_evaluation.csv` | The last 28 days, released after the competition |
| `calendar.csv` | Dates, holidays and SNAP (food-assistance) days |
| `sell_prices.csv` | Price per item, store and week |

The first, third and fourth are on Kaggle. The organisers' [M5 repository](https://github.com/Mcompetitions/M5-methods) links to a folder with all four,
and [Nixtla's copy](https://github.com/Nixtla/m5-forecasts) of it was used here (`datasets/m5.zip`, SHA-256
`cc704ba15d6802f8262e6ec7d4c6041e4ad6366a94365e8c84f721e450eed774`).

Checks made: no missing, negative or duplicate rows; the competition's training and evaluation files agree on every day they share; no units
sold in a week without a price.
