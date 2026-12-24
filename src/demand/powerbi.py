"""Export the Power BI tables and write the model as a Power BI project (TMDL files)."""
import json
import shutil

import duckdb
import pandas as pd

from .config import DB_PATH, LIST_SIZE, OUT_DIR, ROOT, TEST
from .powerbi_report import write_report

FOLDER = r"C:\demand-powerbi"
T = "\t"
MTYPE = {"int64": "Int64.Type", "double": "type number", "string": "type text", "dateTime": "type date"}
DATES = {"week_start"}
NAMES = {"ml_mean": "ML model (in use)", "average_4": "Four-week average", "naive": "Repeat last week"}
_in = lambda e, m: f'CALCULATE ( {e}, REMOVEFILTERS ( dim_method ), dim_method[method] = "{m}" )'
MEASURES = {
    "kpi_cell": [
        ("WMAPE", "DIVIDE ( SUM ( kpi_cell[abs_error] ), SUM ( kpi_cell[units] ) )", "0.0%", "Sum of absolute errors divided by units sold"),
        ("Bias", "DIVIDE ( SUM ( kpi_cell[error] ), SUM ( kpi_cell[units] ) )", "+0.0%;-0.0%;0.0%", "Forecast minus sold, divided by units sold. Above zero is too high"),
        ("WMAPE in use", _in("[WMAPE]", "ml_mean"), "0.0%", "WMAPE of the ML model"),
        ("WMAPE naive", _in("[WMAPE]", "naive"), "0.0%", "WMAPE of repeating last week's sales"),
        ("Forecast Value Added pts", "( [WMAPE naive] - [WMAPE in use] ) * 100", "+0.0;-0.0;0.0", "Points of WMAPE the ML model saves against repeating last week"),
        ("Bias in use", _in("[Bias]", "ml_mean"), "+0.0%;-0.0%;0.0%", "Bias of the ML model"),
        ("Units Sold", 'CALCULATE ( SUM ( kpi_cell[units] ), REMOVEFILTERS ( dim_method ), dim_method[method] = "ml_mean", kpi_cell[horizon] = 1 )', "#,0", "Counted once per week, from the 1-week-ahead rows"),
    ],
    "exceptions": [
        ("Listed Items", "COUNTROWS ( exceptions )", "#,0", "Item-store pairs on the exception list"),
        ("Listed Error Value", "SUM ( exceptions[error_value] )", "$#,0", "Units of error times shelf price, over 4 weeks"),
        ("Share of Error Value", "DIVIDE ( [Listed Error Value], SUM ( review_totals[error_value] ) )", "0.0%", "Of the error value of every item in the same reviews and categories"),
        ("Share Over-forecast", "DIVIDE ( SUM ( exceptions[over] ), [Listed Items] )", "0.0%", "Listed items where the forecast was above sales"),
        ("Units in Review", "SUM ( exceptions[units] )", "#,0", "Units sold in the 4 weeks"),
        ("Forecast in Review", "SUM ( exceptions[forecast] )", "#,0", "Units forecast for the 4 weeks"),
    ],
    "stock_curve": [
        ("Fill Rate", "AVERAGE ( stock_curve[fill_rate] )", "0.0%", "Units sold divided by units wanted in the simulation"),
        ("Stock Value $k", "AVERAGE ( stock_curve[stock_value] ) / 1000", "#,0", "Average stock at the end of the week, at shelf price"),
        ("Stock at 95% $k", "CALCULATE ( SUM ( stock_at_95[stock_value] ) / 1000 )", "#,0", "Stock needed for a 95% fill rate"),
        ("Weeks at 95%", "SUM ( stock_at_95[weeks_of_supply] )", "0.00", "The same stock in weeks of sales"),
    ],
}


def _type(d, c):
    s = str(d[c].dtype)
    return "dateTime" if c in DATES else "int64" if "int" in s else "double" if "float" in s else "string"


def table(name, measures=()):
    d = pd.read_csv(OUT_DIR / "powerbi" / f"{name}.csv")
    cols = [(c, _type(d, c)) for c in d.columns]
    out = [f"table {name}", ""]
    for m, e, f, desc in measures:
        out += [f"{T}/// {desc}", f"{T}measure '{m}' = {e}", f"{T*2}formatString: {f}", ""]
    for c, t in cols:
        out += [f"{T}column '{c}'" if " " in c else f"{T}column {c}", f"{T*2}dataType: {t}"] + \
               ([f"{T*2}formatString: yyyy-mm-dd"] if t == "dateTime" else []) + \
               [f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: {c}", ""]
    types = ", ".join('{"%s", %s}' % (c, MTYPE[t]) for c, t in cols)
    return "\n".join(out + [
        f"{T}partition {name} = m", f"{T*2}mode: import", f"{T*2}source =", f"{T*4}let",
        f'{T*5}Source = Csv.Document(File.Contents("{FOLDER}\\{name}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        f"{T*5}Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'{T*5}Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")', f"{T*4}in", f"{T*5}Typed", ""])


RELATIONSHIPS = [("rel_cell_week", "kpi_cell.target_week", "dim_week.week"), ("rel_cell_method", "kpi_cell.method", "dim_method.method"),
                 ("rel_cell_cat", "kpi_cell.cat_id", "dim_category.cat_id"), ("rel_exc_cat", "exceptions.cat_id", "dim_category.cat_id"),
                 ("rel_exc_review", "exceptions.review", "dim_review.review"), ("rel_tot_review", "review_totals.review", "dim_review.review"),
                 ("rel_tot_cat", "review_totals.cat_id", "dim_category.cat_id"), ("rel_curve_method", "stock_curve.method", "dim_method.method"),
                 ("rel_95_method", "stock_at_95.method", "dim_method.method")]
TABLES = ["kpi_cell", "exceptions", "review_totals", "stock_curve", "stock_at_95", "dim_week", "dim_method", "dim_category", "dim_review"]


def write_model():
    root = ROOT / "powerbi" / "demand_planning.SemanticModel"
    shutil.rmtree(root, ignore_errors=True)
    tables = {t: table(t, MEASURES.get(t, ())) for t in TABLES}
    roles = {"Demand Planning Manager": f"role 'Demand Planning Manager'\n{T}modelPermission: read\n",
             **{f"{c.title()} Planner": f"role '{c.title()} Planner'\n{T}modelPermission: read\n\n{T}tablePermission dim_category = dim_category[cat_id] = \"{c}\"\n"
                for c in ("FOODS", "HOBBIES", "HOUSEHOLD")}}
    files = {"definition.pbism": json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                             "version": "4.2", "settings": {}}, indent=2),
             "definition/database.tmdl": f"database\n{T}compatibilityLevel: 1600\n",
             "definition/model.tmdl": f"model Model\n{T}culture: en-US\n{T}defaultPowerBIDataSourceVersion: powerBI_V3\n{T}sourceQueryCulture: en-US\n\n"
                                      f"{T}annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "\n".join(f"ref table {t}" for t in tables) + "\n\n"
                                      + "\n".join(f"ref role '{r}'" for r in roles) + "\n",
             "definition/relationships.tmdl": "\n".join(f"relationship {n}\n{T}fromColumn: {a}\n{T}toColumn: {b}\n" for n, a, b in RELATIONSHIPS),
             **{f"definition/tables/{t}.tmdl": x for t, x in tables.items()}, **{f"definition/roles/{r}.tmdl": x for r, x in roles.items()}}
    for f, text in files.items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(text)


def main():
    con, out = duckdb.connect(str(DB_PATH), read_only=True), OUT_DIR / "powerbi"
    out.mkdir(parents=True, exist_ok=True)
    methods = ", ".join(f"'{m}'" for m in NAMES)
    save = lambda name, q: con.execute(q).df().to_csv(out / f"{name}.csv", index=False)
    save("kpi_cell", f"""SELECT target_week, horizon, method, cat_id, dept_id, store_id, CAST(SUM(units) AS BIGINT) AS units, ROUND(SUM(abs_error), 3) AS abs_error,
                         ROUND(SUM(error), 3) AS error FROM kpi_cell WHERE period = 'test' AND method IN ({methods}) GROUP BY ALL ORDER BY ALL""")
    save("exceptions", f"""SELECT review, cat_id, dept_id, item_id, store_id, rank_in_category, CAST(units AS BIGINT) AS units, ROUND(forecast, 1) AS forecast,
                         ROUND(error_value, 2) AS error_value, CASE WHEN forecast > units THEN 1 ELSE 0 END AS over, reason
                         FROM rpt_review WHERE rank_in_category <= {LIST_SIZE} ORDER BY review, cat_id, rank_in_category""")
    save("review_totals", "SELECT review, cat_id, COUNT(*) AS items, ROUND(SUM(error_value), 2) AS error_value FROM rpt_review GROUP BY ALL ORDER BY ALL")
    save("dim_week", f"SELECT week, CAST(week_start AS DATE) AS week_start, COALESCE(events, '') AS events FROM dim_week WHERE week BETWEEN {TEST[0]} AND {TEST[1]} ORDER BY week")
    save("dim_review", """SELECT r.review, LPAD(CAST(r.review AS VARCHAR), 2, '0') || ': ' || STRFTIME(a.week_start, '%d %b %Y') AS "Review period"
                          FROM (SELECT DISTINCT review, from_week FROM rpt_review) r JOIN dim_week a ON a.week = r.from_week ORDER BY 1""")
    pd.DataFrame({"method": list(NAMES), "method_name": list(NAMES.values())}).to_csv(out / "dim_method.csv", index=False)
    pd.DataFrame({"cat_id": ["FOODS", "HOBBIES", "HOUSEHOLD"]}).to_csv(out / "dim_category.csv", index=False)
    c = pd.read_csv(OUT_DIR / "stock_curve.csv")
    c[c.method.isin(NAMES)][["method", "z", "fill_rate", "stock_value", "weeks_of_supply"]].to_csv(out / "stock_curve.csv", index=False)
    s = pd.read_csv(OUT_DIR / "stock_at_fill_rate.csv")
    s[s.method.isin(NAMES) & (s.fill_rate == .95)][["method", "stock_value", "weeks_of_supply"]].to_csv(out / "stock_at_95.csv", index=False)
    write_model()
    write_report()


if __name__ == "__main__":
    main()
