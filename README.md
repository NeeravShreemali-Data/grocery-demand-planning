# Grocery Demand Planning: Which Forecasts to Trust, Which to Check, and What Accuracy Is Worth

A planner cannot check 30,000 forecasts a week. This project forecasts weekly sales for 30,490 item-store pairs, measures whether the
forecasts beat simple methods, ranks the few worth a planner's time, and works out what better accuracy saves in stock.

> **Public data, US stores.** The data is Walmart's M5 dataset: 68 million units sold in 10 stores, 2011 to 2016. Results describe this data, not any
> Canadian retailer. The stock savings come from a simulation.

![Stock needed for each fill rate](images/stock.png)

## Results

The last 52 weeks, kept apart from every modelling choice. Forecasts are 1 to 4 weeks ahead.

| Method | Error (WMAPE) | Bias | Stock for a 95% fill rate |
| --- | --- | --- | --- |
| **ML model (in use)** | **38.5%** | -3.1% | **$985k** |
| Exponential smoothing | 41.0% | -1.6% | $1,073k |
| Four-week average | 41.4% | -1.1% | $1,086k |
| Repeat last week | 45.9% | -0.7% | $1,329k |

- **The ML forecast needs 26% less stock than repeating last week, and 8% less than exponential smoothing,** for the same service. The second figure is
  the fair test of whether machine learning is worth it. It beat smoothing in all 52 weeks and all 10 stores.
- **The model with the smallest error was not chosen.** It under-forecasts by 8.6%, because aiming for small errors on slow-selling items means aiming low.
- **1% of items hold 11% of the cost of forecast errors.** That is the planner's list, with a likely reason attached where the data shows one.
- **Correcting the list automatically made it worse:** error on those items rose from 30.5% to 36.7%. The list is for people to investigate.

The findings are in the [review memo](docs/03_review_memo.md).

![Error and bias by method](images/methods.png)

![Exceptions by reason](images/exceptions.png)

### Power BI report

![Forecast accuracy page](images/powerbi/01_forecast_accuracy.png)

![Exception list page](images/powerbi/02_exception_list.png)

[The third page](images/powerbi/03_stock.png) shows the stock comparison. Each category planner sees only their own category.

## What is built

| Layer | What it does | Where |
| --- | --- | --- |
| SQL model | 60 million daily rows reshaped to a weekly planning table in DuckDB; window functions find suspected stockouts | `sql/01`-`03` |
| Forecasts | Four simple methods and two LightGBM models, tested week by week over 2 years | `src/demand/forecast.py` |
| KPIs and exceptions | WMAPE, bias, forecast value added, and the ranked list, in SQL | `sql/04`-`05` |
| Stock simulation | The same 52 weeks run with each forecast, compared at equal service | `src/demand/inventory.py` |
| Question layer | Plain-language questions turned into checked queries by a local AI model | `src/demand/ask/` |
| Power BI | Three pages, 17 DAX measures, row-level security by category | `powerbi/` |

## Asking questions in plain language

A planner can ask "Which department are we most accurate in?" A local model (Qwen3 4B, on a laptop) fills in a small form; code checks the form, runs the
query and writes the answer. The model never writes SQL or a figure.

On 20 questions kept apart from tuning it got **17 right**, against 9 for keyword rules, and declined all 6 it should not answer, such as "What will we sell in
July?". That is useful, not dependable, so every answer states the period, method and filters it used. Details are in the [AI card](docs/05_ai_card.md).

## Run it

```bash
pip install -r requirements.txt
# download 4 files into data/raw/ (see data/README.md)
python run_pipeline.py        # about 45 minutes, nearly all model fitting
python -m pytest              # 46 tests; those that need the data are skipped without it
```

## Documents

| Document | What it covers |
| --- | --- |
| [Requirements and KPIs](docs/01_requirements_and_kpis.md) | The request, and one definition for each measure |
| [Method](docs/02_method.md) | Test design, models, stock simulation, limits |
| [Review memo](docs/03_review_memo.md) | The answer for the demand planning manager |
| [Power BI report](docs/04_powerbi_report.md) | Pages, expected values, security roles |
| [AI card](docs/05_ai_card.md) | What the question layer may do, and how it scored |
| [AI usage log](docs/06_ai_usage_log.md) | What the AI coding assistant did and how it was checked |

## Limits

- US stores; nothing here is a claim about Canadian grocery.
- A zero in the data can mean no demand or an empty shelf. The project flags unlikely zeros but cannot know.
- The stock simulation uses recorded sales as demand and shelf prices as value, with no case sizes, shelf space or spoilage.
- The model runs 3.1% low over the test year. That should be tracked in use.

## Sources

- [M5 Forecasting - Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy), Kaggle; [M5 methods repository](https://github.com/Mcompetitions/M5-methods).

Built with an AI coding assistant; what it did and how the work was checked is in [docs/06_ai_usage_log.md](docs/06_ai_usage_log.md).

---

**Neerav Shreemali** · [Portfolio](https://neerav-shreemali.pages.dev/) · [LinkedIn](https://www.linkedin.com/in/neerav-shreemali-75333b152/) · [GitHub](https://github.com/NeeravShreemali-Data)
