# AI usage log

This project was built with an AI coding assistant (Claude). This log records what the assistant drafted, how the work was checked, and what
changed after review.

## What the assistant drafted

The SQL, forecasting code, stock simulation, question layer, tests, charts, documents, and the Power BI model and pages. It also ran the local model on my laptop,
and opened, checked and saved the report in Power BI Desktop there.

## How the work was checked

- **Reconciliation:** 68,156,315 units in the raw files, in the reshaped table, and in the weekly table plus the two left-over days.
- **No future data:** a test changes everything after the forecast week and checks that the model's inputs do not move.
- **Hand-worked cases** for smoothing, the stock simulation, stockout flags, KPI answers and safety stock.
- **Fair comparison:** settings chosen on one year, results reported on the next.
- **Figures in the documents** are compared with the output files by tests.
- **Every chart and report page** was looked at.

## Problems found and fixed during review

| Problem | How it was found | Fix |
| --- | --- | --- |
| Some "stockouts" lasted over 1,000 days | Reading the longest ones | Split into suspected stockouts and items off sale |
| Orders in the stock simulation arrived a week late | Writing a test with a hand-worked answer | Corrected the delivery step |
| "Orthodox Christmas" was treated as Christmas | Counting holiday weeks | Exact matching, with a test |
| "Units sold" would have been counted 4 times, once per forecast | Thinking through the query before using it | Totals now use one forecast per week, with a test |
| The first chart title said the median model "would leave shelves short"; the simulation did not support that | Checking the claim against the stock results | Title now states only the measured bias |
| Two Power BI measures clashed with column names | Opening the report | Renamed, with a test for clashes |

## What a person must still do

- Be able to explain WMAPE, bias, forecast value added and the stock simulation without notes.
- Decide on every exception. Nothing here changes a forecast or an order.
