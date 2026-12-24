# Power BI report

| File | What it is |
| --- | --- |
| `powerbi/demand_planning.pbix` | The finished report, with its data |
| `powerbi/demand_planning.pbip` | The same report as text files (TMDL model, JSON pages), written by `src/demand/powerbi.py` and `powerbi_report.py` |

To refresh, or to open the text version, copy the CSV files in `outputs/powerbi/` to `C:\demand-powerbi` and choose **Refresh**.

| Page | What it shows |
| --- | --- |
| Forecast accuracy | WMAPE against repeating last week, forecast value added and bias; by week, department and store |
| Exception list | The items to check in each review, with reason and value of the error |
| Stock | Stock needed for each fill rate, by method |

## Expected values, no filters

| Card | Expected |
| --- | --- |
| WMAPE, ML model | 38.5% |
| WMAPE, repeat last week | 45.9% |
| Forecast value added, points | +7.4 |
| Bias, ML model | -3.1% |
| Items on the list | 3,900 |
| Value of their errors | $2,086,933 |
| Share of all error value | 11.4% |
| Forecast too high | 37.0% |

Checked in Power BI Desktop on 23 December 2026: every card matched.

## Row-level security

The Foods, Hobbies and Household Planner roles each see one category; the Demand Planning Manager sees everything. Tested with **View as** for the
Hobbies Planner: 1,300 items, $445,683 of errors and a WMAPE of 46.0%, the same as a separate calculation in Python. The Stock page is a total for the
whole range and is not filtered by role. In the Power BI service, people still have to be assigned to the roles.
